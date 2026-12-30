# -*- coding: utf-8 -*-
"""Render one PNG from an ODB (contour plot) or an INP (assembly with BC / load symbols).
Run by abq.py:  abaqus cae noGUI=cae_render.py -- <params.json>      (Abaqus Python 2.7)
"""
from abaqus import *
from abaqusConstants import *
from caeModules import *
import json
import sys


def quiet(fn, *a, **k):
    try:
        return fn(*a, **k)
    except Exception:
        return None


def displayed_bbox(odb, instance=None, setname=None):
    """bbox of the nodes that are actually shown (instance / set / whole assembly)"""
    xs, ys, zs = [], [], []
    for inst in odb.rootAssembly.instances.values():
        if instance and inst.name != str(instance):
            continue
        wanted = None
        if setname:
            wanted = set()
            for coll, kind in ((inst.nodeSets, 'node'), (inst.elementSets, 'elem')):
                if str(setname) in coll.keys():
                    for n in coll[str(setname)].nodes:
                        wanted.add(int(n.label))
            if not wanted:
                continue
        for n in inst.nodes:
            if wanted is not None and int(n.label) not in wanted:
                continue
            c = n.coordinates
            xs.append(float(c[0]))
            ys.append(float(c[1]))
            zs.append(float(c[2]))
    if not xs:
        return None
    return ((min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs)))


def fit_box(vp, bb, view, img_w, img_h, margin=1.16):
    """frame the given bbox with a parallel projection, keeping the image aspect ratio"""
    (x0, x1), (y0, y1), (z0, z1) = bb
    cx, cy, cz = (x0 + x1) / 2.0, (y0 + y1) / 2.0, (z0 + z1) / 2.0
    sx, sy, sz = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6), max(z1 - z0, 1e-6)
    span = max(sx, sy, sz)
    up = (0.0, 1.0, 0.0)
    if view in ('Front', 'Back', 'Iso'):
        w, h = sx, sy
    elif view in ('Left', 'Right'):
        w, h = sz, sy
    else:  # Top / Bottom
        w, h = sx, sz
        up = (0.0, 0.0, -1.0)
    if view == 'Iso':
        w, h = (sx + sy) * 0.72, (sy + sz) * 0.72
    w *= margin
    h *= margin
    aspect = float(img_w) / float(img_h)
    if w / h < aspect:
        w = h * aspect
    else:
        h = w / aspect
    dirs = {'Front': (0.0, 0.0, 1.0), 'Back': (0.0, 0.0, -1.0), 'Left': (-1.0, 0.0, 0.0),
            'Right': (1.0, 0.0, 0.0), 'Top': (0.0, 1.0, 0.0), 'Bottom': (0.0, -1.0, 0.0),
            'Iso': (1.0, 1.0, 1.0)}
    d = dirs.get(view, dirs['Front'])
    dist = span * 4.0 + 1.0
    vp.view.setValues(cameraPosition=(cx + d[0] * dist, cy + d[1] * dist, cz + d[2] * dist),
                      cameraTarget=(cx, cy, cz), cameraUpVector=up,
                      width=w, height=h, projection=PARALLEL,
                      nearPlane=span * 0.01, farPlane=span * 40.0)


def main():
    P = json.load(open(sys.argv[-1]))
    vp = session.viewports['Viewport: 1']
    quiet(vp.makeCurrent)
    quiet(vp.maximize)
    quiet(session.graphicsOptions.setValues, backgroundStyle=SOLID, backgroundColor='#FFFFFF')
    quiet(session.printOptions.setValues, vpDecorations=OFF, vpBackground=(OFF if P.get('no_legend') else ON),
          reduceColors=False)
    quiet(session.pngOptions.setValues, imageSize=(int(P['width']), int(P['height'])))
    info = ''
    if P['kind'] == 'odb':
        odb = session.openOdb(name=str(P['path']), readOnly=True)
        vp.setValues(displayedObject=odb)
        od = vp.odbDisplay
        if P.get('instance'):
            try:
                from displayGroupOdbToolset import LeafFromPartInstance
                leaf = LeafFromPartInstance(str(P['instance']))
                dg = session.DisplayGroup(name='POST_VIEW', leaf=leaf)
                od.setValues(visibleDisplayGroups=(dg,))
                info = 'instance=%s ' % P['instance']
            except Exception as e:
                info = 'instance=%s (display group failed: %r) ' % (P['instance'], e)
        if P.get('set'):
            try:
                from displayGroupOdbToolset import LeafFromElementLabels, LeafFromNodeLabels
                target = None; kind = None; holder = None
                for inst in odb.rootAssembly.instances.values():
                    if str(P['set']) in inst.elementSets.keys():
                        target = inst.elementSets[str(P['set'])]; kind = 'element'; holder = inst.name; break
                    if str(P['set']) in inst.nodeSets.keys():
                        target = inst.nodeSets[str(P['set'])]; kind = 'node'; holder = inst.name; break
                if target is not None:
                    if kind == 'element':
                        labels = [int(e.label) for e in target.elements]
                        leaf = LeafFromElementLabels(holder, labels)
                    else:
                        labels = [int(n.label) for n in target.nodes]
                        leaf = LeafFromNodeLabels(holder, labels)
                    dg = session.DisplayGroup(name='POST_SET', leaf=leaf)
                    od.setValues(visibleDisplayGroups=(dg,))
                    info += 'set=%s ' % P['set']
                else:
                    info += 'set=%s not-found ' % P['set']
            except Exception as e:
                info += 'set failed=%r ' % e
        names = odb.steps.keys()
        si = len(names) - 1
        if P.get('step') is not None:
            s = str(P['step'])
            if s in names:
                si = names.index(s)
            elif s.lstrip('-').isdigit():
                si = int(s) % len(names)
        frames = odb.steps[names[si]].frames
        fi = len(frames) - 1 if P.get('frame') is None else int(P['frame'])
        od.setFrame(step=si, frame=fi)
        fo = frames[fi].fieldOutputs
        var = str(P.get('var') or ('S' if 'S' in fo.keys() else 'U'))
        if var not in fo.keys():
            raise ValueError('field %s not in this frame; available: %s' % (var, ', '.join(fo.keys())))
        f = fo[var]
        pos = f.locations[0].position
        ref = None
        if P.get('comp'):
            ref = (COMPONENT, str(P['comp']))
        elif P.get('inv'):
            ref = (INVARIANT, str(P['inv']))
        elif MISES in f.validInvariants:
            ref = (INVARIANT, 'Mises')
        elif MAGNITUDE in f.validInvariants:
            ref = (INVARIANT, 'Magnitude')
        if ref:
            od.setPrimaryVariable(variableLabel=var, outputPosition=pos, refinement=ref)
        else:
            od.setPrimaryVariable(variableLabel=var, outputPosition=pos)
        spec = str(P.get('spectrum') or '').lower()
        if spec:
            try:
                od.contourOptions.setValues(spectrum=(REVERSED_RAINBOW if spec in ('reverse', 'reversed') else RAINBOW))
            except Exception as e:
                info += 'spectrum failed=%r ' % e
        try:
            if P.get('mesh'):
                try:
                    od.contourOptions.setValues(contourEdges=ON, contourEdgeColor='Black',
                                                contourEdgeStyle=SOLID)
                except Exception:
                    od.contourOptions.setValues(contourEdges=ON)
            else:
                od.contourOptions.setValues(contourEdges=OFF)
                for vkw in ({'visibleEdges': FEATURE}, {'visibleEdges': 'FEATURE'}):
                    try:
                        od.commonOptions.setValues(**vkw)
                        info += 'visibleEdges=%r ' % (vkw,)
                        break
                    except Exception as e:
                        info += 've failed=%r ' % e
        except Exception as e:
            info += 'contourEdges failed=%r ' % e
        info += 'mesh=%s ' % ('on' if P.get('mesh') else 'off')
        if P.get('cmin') is not None or P.get('cmax') is not None:
            try:
                kw = {'maxAutoCompute': OFF, 'minAutoCompute': OFF}
                if P.get('cmin') is not None:
                    kw['minValue'] = float(P['cmin'])
                if P.get('cmax') is not None:
                    kw['maxValue'] = float(P['cmax'])
                if P.get('cintervals') is not None:
                    kw['numIntervals'] = int(P['cintervals'])
                od.contourOptions.setValues(**kw)
            except Exception as e:
                info += 'contour limits failed=%r ' % e
        legend_on = OFF if P.get('no_legend') else ON
        for kw in ({'legend': legend_on}, {'title': OFF}, {'state': OFF}, {'triad': OFF}, {'compass': OFF},
                   {'legendDecimalPlaces': 1}):
            try:
                vp.viewportAnnotationOptions.setValues(**kw)
            except Exception as e:
                info += 'annot %r failed=%r ' % (kw, e)
        info += 'legend_state=%r ' % (vp.viewportAnnotationOptions.legend,)
        deformed = P.get('deformed') and 'U' in fo.keys()
        if P.get('vector'):
            try:
                od.setPlotMode(SYMBOL)
                od.setSymbolVariable(variableLabel='U', outputPosition=NODAL)
                od.display.setValues(plotState=(SYMBOLS_ON_DEF if deformed else SYMBOLS_ON_UNDEF,))
                info += ' vector=U'
            except Exception as e:
                info += ' vector failed=%r' % e
                od.display.setValues(plotState=(CONTOURS_ON_DEF if deformed else CONTOURS_ON_UNDEF,))
        else:
            od.display.setValues(plotState=(CONTOURS_ON_DEF if deformed else CONTOURS_ON_UNDEF,))
        if P.get('scale'):
            quiet(od.commonOptions.setValues, deformationScaling=UNIFORM, uniformScaleFactor=float(P['scale']))
        quiet(vp.viewportAnnotationOptions.setValues, legendFont='-*-verdana-medium-r-normal-*-*-120-*-*-p-*-*-*',
              titleFont='-*-verdana-medium-r-normal-*-*-100-*-*-p-*-*-*', stateFont='-*-verdana-medium-r-normal-*-*-100-*-*-p-*-*-*')
        info = (info or '') + 'step=%s frame=%d var=%s %s %s' % (names[si], fi, var, ref[1] if ref else '',
                                                               'deformed' if deformed else 'undeformed')
    else:
        m = mdb.ModelFromInputFile(name='PREVIEW', inputFileName=str(P['path']))
        a = m.rootAssembly
        vp.setValues(displayedObject=a)
        names = m.steps.keys()
        sname = str(P['step']) if P.get('step') and str(P['step']) in names else names[-1]
        quiet(vp.assemblyDisplay.setValues, step=sname)
        quiet(vp.assemblyDisplay.setValues, loads=ON, bcs=ON, predefinedFields=ON, interactions=ON, constraints=ON,
              connectors=ON)
        quiet(vp.assemblyDisplay.setValues, mesh=ON)
        quiet(vp.assemblyDisplay.meshOptions.setValues, meshTechnique=OFF)
        info = 'model from INP, step=%s, symbols: BC/loads/interactions' % sname
    vp.view.setValues(session.views[str(P['view'])])
    quiet(vp.view.fitView)
    # fit the *displayed* part only: fitView still frames the whole assembly, which leaves
    # a small model in a big white page when only one instance / set is shown
    try:
        if P['kind'] == 'odb':
            bb = displayed_bbox(odb, P.get('instance'), P.get('set'))
            if bb and P.get('fitcontent'):
                fit_box(vp, bb, str(P['view']), int(P['width']), int(P['height']))
                info += 'fit=content '
            else:
                vp.view.fitView()
                quiet(vp.view.zoom, 0.72)
                info += 'fit=view0.9 '
    except Exception as e:
        info += 'fit failed=%r ' % e
    if P.get('zoom'):
        quiet(vp.view.zoom, float(P['zoom']))
    if P.get('panx') is not None or P.get('pany') is not None:
        quiet(vp.view.pan, float(P.get('panx') or 0.0), float(P.get('pany') or 0.0))
    info += 'legend_before_print=%r ' % (vp.viewportAnnotationOptions.legend,)
    session.printToFile(fileName=str(P['out']), format=PNG, canvasObjects=(vp,))
    try:
        open(str(P['out']) + '.info', 'w').write(info)
    except Exception:
        pass
    print('RENDER_INFO ' + info)


main()
