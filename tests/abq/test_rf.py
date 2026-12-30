"""Synthetic RF data only. No installation, ODB or Abaqus process required."""
import contextlib
import csv
import io
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/underground'))
import odb_rf_export as export
import rf_to_cload as convert


class Transfer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT / 'work')
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.table = self.folder / 'rf.csv'
        self.out = self.folder / 'load.txt'
        self.node = NS(label=7, coordinates=(1.0, 2.0), instanceName='ROCK-1')
        self.region = NS(nodes=[self.node])
        self.part = NS(name='ROCK-1', nodeSets={'CUT': self.region}, getNodeFromLabel=lambda n: self.node)
        self.value = NS(instance=self.part, nodeLabel=7, data=(10., -3.))
        self.values = [self.value]
        self.field = NS(componentLabels=('RF1', 'RF2'), getSubset=Mock(return_value=NS(values=self.values)))
        self.assembly = NS(instances={'ROCK-1': self.part}, nodeSets={})
        self.odb = NS(steps={'HOLD': NS(frames=[None, NS(fieldOutputs={'RF': self.field})])},
                      rootAssembly=self.assembly, close=Mock())
        self.open = Mock(return_value=self.odb)
        self.enterContext(patch.dict(sys.modules, {'odbAccess': NS(openOdb=self.open)}))
        self.log = io.StringIO()
        self.enterContext(contextlib.redirect_stdout(self.log))
        self.enterContext(contextlib.redirect_stderr(self.log))

    def extract(self, selector='ROCK-1:CUT', dofs='1,2', step='HOLD', frame='-1'):
        return export.main(['export', 'src.odb', step, frame, str(self.table), selector, dofs])

    def load(self, *args):
        return convert.main([str(self.table), '--out', str(self.out)] + list(args))

    def rows(self):
        with self.table.open(encoding='utf8', newline='') as f:
            return list(csv.DictReader(f))

    def test_chain_2d(self):
        self.assertEqual(self.extract(), 0, self.log.getvalue())
        self.odb.close.assert_called_once()
        self.open.assert_called_once_with('src.odb', readOnly=True)
        self.field.getSubset.assert_called_once_with(region=self.region)
        rows = self.rows()
        self.assertEqual([r['dof'] for r in rows], ['1', '2'])
        self.assertEqual([rows[0][k] for k in ('node','x','y','z','step','frame','region')],
                         ['ROCK-1.7','1','2','','HOLD','1','ROCK-1:CUT'])
        self.assertEqual(self.load('--amplitude', 'REL'), 0)
        self.assertEqual(self.out.read_text(), '*Cload, amplitude=REL\nROCK-1.7, 1, 10\nROCK-1.7, 2, -3\n')
        self.assertIn('rows: 2  nodes: 1', self.log.getvalue())

    def test_double_3d_component_order(self):
        self.node.coordinates = (1., 2., 3.)
        self.field.componentLabels = ['RF3', 'RF2', 'RF1']
        self.value.precision = 'DOUBLE_PRECISION'
        self.value.dataDouble = (12., 13., 14.)
        self.assertEqual(self.extract('CUT', '1,3'), 0)
        self.assertEqual(self.load('--scale', '0.5', '--flip'), 0)
        self.assertEqual(self.out.read_text(), '*Cload\nROCK-1.7, 1, -7\nROCK-1.7, 3, -6\n')

    def test_assembly_two_instances(self):
        second = NS(label=7, coordinates=(2., 3.))
        part = NS(name='LINER', getNodeFromLabel=lambda n: second, nodeSets={})
        self.assembly.instances['LINER'] = part
        self.assembly.nodeSets['CUT'] = NS(nodes=[[self.node], [second]], instanceNames=['ROCK-1', 'LINER'])
        self.values.append(NS(instance=part, nodeLabel=7, data=(-8., 2.)))
        self.assertEqual(self.extract('CUT'), 2)
        self.assertEqual(self.extract('ASSEMBLY:CUT'), 0)
        self.assertEqual(self.load(), 0)
        self.assertIn('nodes: 2', self.log.getvalue())
        self.assertIn('LINER.7, 2, 2', self.out.read_text())

    def test_no_fallback(self):
        self.assembly.instances['COPY'] = NS(nodeSets={'CUT': self.region})
        for name in ('', 'MISSING', 'MISSING:CUT', 'CUT', 'ASSEMBLY:CUT'):
            self.assertEqual(self.extract(name), 2)
        self.field.getSubset.assert_not_called()
        self.assertFalse(self.table.exists())

    def test_step_frame_field(self):
        for kwargs in ({'step':'OTHER'}, {'frame':'-2'}, {'frame':'3'}, {'dofs':'1,3'}, {'dofs':'1,1'}, {'dofs':'4'}):
            self.assertEqual(self.extract(**kwargs), 2)
        self.odb.steps['HOLD'].frames[-1].fieldOutputs.clear()
        self.assertEqual(self.extract(), 2)
        self.assertFalse(self.table.exists())

    def test_coverage(self):
        self.values.append(self.value)
        self.assertEqual(self.extract(), 2)
        self.values.pop()
        self.region.nodes.append(NS(label=8))
        self.assertEqual(self.extract(), 2)
        self.region.nodes.clear()
        self.assertEqual(self.extract(), 2)
        self.assertFalse(self.table.exists())

    def test_missing_coordinates_or_data(self):
        self.value.data = (float('nan'), 0.)
        self.assertEqual(self.extract(), 2)
        self.value.data = (1., 0.)
        for coords in ((), (float('inf'), 0.), None):
            self.node.coordinates = coords
            self.assertEqual(self.extract(), 2)
        self.value.instance = None
        self.assertEqual(self.extract(), 2)
        self.assertFalse(self.table.exists())

    def test_partial_or_inconsistent_table(self):
        self.assertEqual(self.extract(), 0)
        rows = self.rows()
        for data in (rows[:1], [rows[0], dict(rows[1], x=100)], [rows[0], dict(rows[1], frame=3)],
                     [rows[0], dict(rows[1], dof=3)], [rows[0], rows[0]]):
            with self.table.open('w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=export.COLUMNS)
                writer.writeheader()
                writer.writerows(data)
            self.assertEqual(self.load(), 2)
            self.assertFalse(self.out.exists())

    def test_legacy(self):
        self.table.write_text('node,dof,rf\n12,1,-2.5\n12,2,3\n')
        self.assertEqual(self.load('--node-prefix', 'ROCK-1.'), 0)
        self.assertIn('ROCK-1.12, 1, -2.5', self.out.read_text())

    def test_invalid_legacy(self):
        for row in ('0,1,2', '1,1.5,3', '7,4,2', '3,2,nan', '4,2,inf', '1,1,3\n1,1,3', ',1,2'):
            self.table.write_text('node,dof,rf\n' + row + '\n')
            self.assertEqual(self.load(), 2)
        self.table.write_text('instance,node,rf1,rf2,rf3,x,y,z\nI,1,1,1,0,1,1,0\n')
        self.assertEqual(self.load(), 2)
        self.assertFalse(self.out.exists())

    def test_output_preservation(self):
        self.assertEqual(self.extract(), 0)
        original = self.table.read_bytes()
        self.assertEqual(self.extract(), 2)
        self.assertEqual(original, self.table.read_bytes())
        self.out.write_bytes(b'existing')
        self.assertEqual(self.load(), 2)
        self.assertEqual(self.out.read_bytes(), b'existing')


if __name__ == '__main__':
    (ROOT / 'work').mkdir(exist_ok=True)
    unittest.main()
