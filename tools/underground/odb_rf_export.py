# -*- coding: utf-8 -*-
"""Export a checked RF subset to long CSV (Abaqus Python 2.7 / 3).

abq python odb_rf_export.py job.odb GEO -1 rf.csv ROCK-1:EXC 1,2
Use ASSEMBLY:SET for an assembly set. A bare set must resolve uniquely.
Only requested translational components are exported. No sign or unit change.
"""
from __future__ import print_function

import csv
import math
import os
import sys


COLUMNS = ['node', 'dof', 'rf', 'x', 'y', 'z', 'odb', 'step', 'frame', 'region', 'dofs', 'node_count']


def number(value):
    value = float(value)
    if math.isinf(value) or math.isnan(value):
        raise ValueError('non-finite RF or coordinate')
    return '%.17g' % value


def select_region(assembly, selector):
    owner, sep, name = selector.rpartition(':')
    if not name or (sep and not owner):
        raise ValueError('invalid node set selector')
    choices = []
    if owner in ('', 'ASSEMBLY') and name in assembly.nodeSets.keys():
        choices.append(('ASSEMBLY', assembly.nodeSets[name]))
    for key in assembly.instances.keys():
        if not owner or owner == key:
            inst = assembly.instances[key]
            if name in inst.nodeSets.keys():
                choices.append((key, inst.nodeSets[name]))
    if len(choices) != 1:
        raise ValueError('missing or ambiguous node set: %s; specify ASSEMBLY:SET or INSTANCE:SET' % selector)
    owner, region = choices[0]
    return owner, name, region


def members(region, owner):
    # Assembly sets may contain a sequence of node arrays, one per instance.
    names = getattr(region, 'instanceNames', None) or ()
    expected = set()
    for i, group in enumerate(region.nodes):
        flat = hasattr(group, 'label')
        for node in ([group] if flat else group):
            instance = getattr(node, 'instanceName', None)
            if owner != 'ASSEMBLY':
                if instance and instance != owner:
                    raise ValueError('instance and set owner disagree')
                instance = owner
            elif not instance:
                if len(names) == 1:
                    instance = names[0]
                elif not flat and len(names) == len(region.nodes):
                    instance = names[i]
            if not instance or not node.label or node.label < 1:
                raise ValueError('unresolved instance or node label')
            key = (instance, node.label)
            if key in expected:
                raise ValueError('duplicate node in set: %s.%d' % key)
            expected.add(key)
    if not expected:
        raise ValueError('empty node set')
    return expected


def collect(odb, step_name, index, selector, dofs):
    if not dofs or len(set(dofs)) != len(dofs) or any(d not in (1, 2, 3) for d in dofs):
        raise ValueError('select unique translational DOFs 1,2,3')
    if step_name not in odb.steps.keys():
        raise ValueError('step not found: ' + step_name)
    frames = odb.steps[step_name].frames
    if not len(frames) or index < -1 or index >= len(frames):
        raise ValueError('invalid frame index')
    index = len(frames) - 1 if index == -1 else index
    outputs = frames[index].fieldOutputs
    if 'RF' not in outputs.keys():
        raise ValueError('RF not in frame')
    field = outputs['RF']
    labels = list(field.componentLabels)
    if any(labels.count('RF%d' % d) != 1 for d in dofs):
        raise ValueError('requested RF component missing or ambiguous: %s' % labels)
    columns = [labels.index('RF%d' % d) for d in dofs]
    owner, name, region = select_region(odb.rootAssembly, selector)
    expected = members(region, owner)
    rows = []
    for value in field.getSubset(region=region).values:
        instance = value.instance
        key = (instance.name if instance is not None else '', value.nodeLabel)
        if key not in expected:
            raise ValueError('unexpected or duplicate RF node: %s.%s' % key)
        expected.remove(key)
        coords = list(instance.getNodeFromLabel(value.nodeLabel).coordinates)
        if len(coords) not in (2, 3):
            raise ValueError('invalid coordinates for %s.%d' % key)
        xyz = [number(v) for v in coords] + [''] * (3 - len(coords))
        data = value.dataDouble if str(getattr(value, 'precision', '')) == 'DOUBLE_PRECISION' else value.data
        if len(data) != len(labels):
            raise ValueError('component count mismatch for %s.%d' % key)
        for dof, col in zip(dofs, columns):
            rows.append(['%s.%d' % key, dof, number(data[col])] + xyz)
    if expected:
        raise ValueError('%d selected nodes have no RF' % len(expected))
    return rows, index, owner + ':' + name


def main(argv):
    if len(argv) != 7:
        print(__doc__)
        return 2
    path, step, frame, out, region, comps = argv[1:]
    try:
        from odbAccess import openOdb
        dofs = [int(d) for d in comps.split(',')]
        odb = openOdb(path, readOnly=True)
        try:
            rows, index, selected = collect(odb, step, int(frame), region, dofs)
        finally:
            odb.close()
        count = len(rows) // len(dofs)
        meta = [os.path.basename(path), step, index, selected, ','.join(str(d) for d in dofs), count]
        sums = {d: number(math.fsum(float(row[2]) for row in rows if row[1] == d)) for d in dofs}
        # Refuse an existing target. Validate the entire subset before creating output.
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0))
        stream = os.fdopen(fd, 'wb') if sys.version_info[0] < 3 else os.fdopen(fd, 'w', encoding='utf-8', newline='')
        with stream as fh:
            writer = csv.writer(fh)
            writer.writerow(COLUMNS)
            for row in rows:
                writer.writerow(row + meta)
        print('step=%s frame=%d region=%s nodes=%d rows=%d' % (step, index, selected, count, len(rows)))
        print('sum RF by DOF: %s' % sums)
        print('wrote: %s' % out)
        return 0
    except Exception as exc:
        print('ERROR: %s' % exc)
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
