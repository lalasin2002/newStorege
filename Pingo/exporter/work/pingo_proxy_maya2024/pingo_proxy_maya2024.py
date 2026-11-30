# -*- coding: utf-8 -*-
import os
import ntpath
import shutil
import uuid

import maya.cmds as cmds
from maya import OpenMaya


WINDOW_NAME = "hong"


# -----------------------------------------------------------------------------
# Basic helpers
# -----------------------------------------------------------------------------

def _ensure_plugin(plugin_name, required=True):
    try:
        if not cmds.pluginInfo(plugin_name, q=True, loaded=True):
            cmds.loadPlugin(plugin_name)
        return True
    except Exception as exc:
        msg = "Could not load plug-in '{}': {}".format(plugin_name, exc)
        if required:
            cmds.warning(msg)
        else:
            print(msg)
        return False


def _long(node):
    if not node:
        return None
    found = cmds.ls(node, long=True) or []
    return found[0] if found else node


def _short(node):
    return str(node).split('|')[-1]


def _node_only(node):
    return _short(node).split(':')[-1]


def _parent(node):
    p = cmds.listRelatives(node, parent=True, fullPath=True) or []
    return p[0] if p else None


def _shapes(node, no_intermediate=False):
    if not node or not cmds.objExists(node):
        return []
    if cmds.nodeType(node) != 'transform':
        return [node]
    result = cmds.listRelatives(node, shapes=True, fullPath=True) or []
    if no_intermediate:
        result = [s for s in result if not _get_bool_attr(s + '.intermediateObject', False)]
    return result


def _shape(node, types=None, no_intermediate=True):
    if not node or not cmds.objExists(node):
        return None
    if cmds.nodeType(node) != 'transform':
        if types and cmds.nodeType(node) not in types:
            return None
        return node
    for s in _shapes(node, no_intermediate=no_intermediate):
        if not types or cmds.nodeType(s) in types:
            return s
    return None


def _descendants(node, node_type=None):
    kwargs = dict(allDescendents=True, fullPath=True)
    if node_type:
        kwargs['type'] = node_type
    return cmds.listRelatives(node, **kwargs) or []


def _get_bool_attr(attr, default=False):
    try:
        return bool(cmds.getAttr(attr))
    except Exception:
        return default


def _get_vec3(node, attr):
    value = cmds.getAttr(node + '.' + attr)
    if value and isinstance(value, (list, tuple)) and isinstance(value[0], (list, tuple)):
        return tuple(value[0])
    if isinstance(value, (list, tuple)):
        return tuple(value[:3])
    return (0.0, 0.0, 0.0)


def _set_vec3(node, attr, value):
    cmds.setAttr(node + '.' + attr, value[0], value[1], value[2], type='double3')


def _set_string_attr(node, attr, value):
    if not cmds.attributeQuery(attr, node=node, exists=True):
        cmds.addAttr(node, longName=attr, dataType='string')
    cmds.setAttr(node + '.' + attr, value, type='string')


def _get_string_attr(node, attr, default=''):
    if not cmds.objExists(node) or not cmds.attributeQuery(attr, node=node, exists=True):
        return default
    try:
        return cmds.getAttr(node + '.' + attr) or default
    except Exception:
        return default


def _selected_transforms():
    result = []
    for item in cmds.ls(selection=True, long=True) or []:
        if cmds.nodeType(item) == 'transform':
            tr = item
        else:
            p = _parent(item)
            tr = p if p and cmds.nodeType(p) == 'transform' else None
        if tr and tr not in result:
            result.append(tr)
    return result


def _incoming_connections(node):
    """Return [(srcPlug, dstPlug), ...] for incoming connections on node."""
    raw = cmds.listConnections(node, source=True, destination=False,
                               plugs=True, connections=True) or []
    result = []
    # With -connections, the first plug in each pair belongs to the queried node.
    for i in range(0, len(raw) - 1, 2):
        local_plug = raw[i]
        other_plug = raw[i + 1]
        if local_plug.startswith(node + '.') or _short(local_plug.split('.')[0]) == _short(node):
            dst, src = local_plug, other_plug
        else:
            src, dst = local_plug, other_plug
        result.append((src, dst))
    return result


def _safe_disconnect(src, dst):
    try:
        if cmds.isConnected(src, dst):
            cmds.disconnectAttr(src, dst)
    except Exception:
        pass


def _safe_connect(src, dst, force=True):
    try:
        if not cmds.objExists(src) or not cmds.objExists(dst):
            return False
        if cmds.isConnected(src, dst):
            return True
        cmds.connectAttr(src, dst, force=force)
        return True
    except Exception:
        return False


def _attr_suffix(plug):
    return plug.split('.', 1)[1] if '.' in plug else ''


def _world_parent(node):
    try:
        if _parent(node):
            return (cmds.parent(node, world=True) or [node])[0]
    except Exception:
        pass
    return node


def _parent_to(node, parent):
    try:
        if parent and cmds.objExists(parent):
            return (cmds.parent(node, parent) or [node])[0]
        return _world_parent(node)
    except Exception:
        return node


# -----------------------------------------------------------------------------
# Plug-ins
# -----------------------------------------------------------------------------

for _plugin in ('AbcExport', 'AbcImport', 'gpuCache'):
    _ensure_plugin(_plugin, required=False)
_ensure_plugin('redshift4maya', required=False)


# -----------------------------------------------------------------------------
# File/time helpers
# -----------------------------------------------------------------------------

class FileTime(object):
    sizeMin = 60
    sizeHour = sizeMin * 60
    sizeDay = sizeHour * 24
    sizeMon = sizeDay * 30
    sizeYear = sizeMon * 12

    def __init__(self, filePath):
        self.filePath = filePath

    def mtime(self):
        if not os.path.exists(self.filePath):
            return 0
        return int(os.path.getmtime(self.filePath))

    def structTime(self):
        import time
        return time.localtime(os.path.getmtime(self.filePath))

    def stringTime(self):
        st = self.structTime()
        return '%04d.%02d.%02d.%02d%02d%02d' % (
            st.tm_year, st.tm_mon, st.tm_mday, st.tm_hour, st.tm_min, st.tm_sec
        )

    def __sub__(self, other):
        a = self.structTime()
        b = other.structTime()
        return ((a.tm_year - b.tm_year) * self.sizeYear +
                (a.tm_mon - b.tm_mon) * self.sizeMon +
                (a.tm_mday - b.tm_mday) * self.sizeDay +
                (a.tm_hour - b.tm_hour) * self.sizeHour +
                (a.tm_min - b.tm_min) * self.sizeMin +
                (a.tm_sec - b.tm_sec))

    def __lt__(self, other): return self.mtime() < other.mtime()
    def __le__(self, other): return self.mtime() <= other.mtime()
    def __eq__(self, other): return self.mtime() == other.mtime()
    def __ne__(self, other): return self.mtime() != other.mtime()
    def __gt__(self, other): return self.mtime() > other.mtime()
    def __ge__(self, other): return self.mtime() >= other.mtime()

    @staticmethod
    def getStrFromMTime(mtime):
        import time
        st = time.localtime(mtime)
        return "%04d?? %02d?? %02d?? %02d:%02d:%02d" % (
            st.tm_year, st.tm_mon, st.tm_mday, st.tm_hour, st.tm_min, st.tm_sec
        )


def makeFolder(pathName):
    if os.path.exists(pathName):
        return None
    os.makedirs(pathName)
    return pathName


def getBackupPath(filePath):
    filename = ntpath.split(filePath)[-1]
    stringtime = FileTime(filePath).stringTime()
    dirpath = os.path.join(os.path.dirname(filePath), '_backup', filename, stringtime)
    makeFolder(dirpath)
    return os.path.join(dirpath, filename)


# -----------------------------------------------------------------------------
# Matrix / DAG helpers
# -----------------------------------------------------------------------------

def listToMatrix(mtxList):
    if isinstance(mtxList, OpenMaya.MMatrix):
        return mtxList

    matrix = OpenMaya.MMatrix()
    if isinstance(mtxList, (list, tuple)) and len(mtxList) == 16:
        values = list(mtxList)
    else:
        values = []
        for i in range(4):
            for j in range(4):
                try:
                    values.append(mtxList(i, j))
                except TypeError:
                    values.append(mtxList[i][j])
    OpenMaya.MScriptUtil.createMatrixFromList(values, matrix)
    return matrix


def matrixToList(matrix):
    if isinstance(matrix, list):
        return matrix
    if isinstance(matrix, tuple):
        return list(matrix)
    result = [0.0] * 16
    for i in range(4):
        for j in range(4):
            result[i * 4 + j] = matrix(i, j)
    return result


def getMObject(inputTarget):
    sel = OpenMaya.MSelectionList()
    sel.add(str(inputTarget))
    obj = OpenMaya.MObject()
    sel.getDependNode(0, obj)
    return obj


def getPivotWorldMatrix(inputTarget):
    target = str(inputTarget)
    rotPivot = cmds.xform(target, q=True, ws=True, rotatePivot=True)
    matrix = cmds.xform(target, q=True, ws=True, matrix=True)
    matrix[12], matrix[13], matrix[14] = rotPivot[0], rotPivot[1], rotPivot[2]
    return listToMatrix(matrix)


def setPivotZero(inputTarget):
    target = str(inputTarget)
    for attr in ('rotatePivot', 'scalePivot', 'rotatePivotTranslate', 'scalePivotTranslate'):
        if cmds.objExists(target + '.' + attr):
            _set_vec3(target, attr, (0.0, 0.0, 0.0))


def setMatrixPreventChildren(target, moveTarget):
    targetChildren = cmds.listRelatives(target, children=True, type='transform', fullPath=True) or []
    poses = [cmds.xform(ch, q=True, ws=True, matrix=True) for ch in targetChildren]
    move_matrix = cmds.xform(moveTarget, q=True, ws=True, matrix=True)
    cmds.xform(target, ws=True, matrix=move_matrix)
    for child, pose in zip(targetChildren, poses):
        if cmds.objExists(child):
            cmds.xform(child, ws=True, matrix=pose)


def getIndexColor(inputDagNode):
    node = str(inputDagNode)
    if cmds.objExists(node + '.overrideColor'):
        return cmds.getAttr(node + '.overrideColor')
    return 0


def setIndexColor(inputDagNode, index):
    node = str(inputDagNode)
    if cmds.objExists(node + '.overrideEnabled'):
        cmds.setAttr(node + '.overrideEnabled', 1)
    if cmds.objExists(node + '.overrideColor'):
        cmds.setAttr(node + '.overrideColor', index)


def isVisible(target):
    current = str(target)
    chain = [current]
    while _parent(current):
        current = _parent(current)
        chain.append(current)
    for node in chain:
        if cmds.objExists(node + '.visibility') and not cmds.getAttr(node + '.visibility'):
            return False
    return True


def copyShapeToTransform(inputShape, inputTransform):
    shape = str(inputShape)
    transform = str(inputTransform)
    before = set(_shapes(transform, no_intermediate=False))
    shape_type = cmds.nodeType(shape)

    src_obj = getMObject(shape)
    target_obj = getMObject(transform)

    if shape_type == 'mesh':
        OpenMaya.MFnMesh(src_obj).copy(src_obj, target_obj)
    elif shape_type == 'nurbsCurve':
        OpenMaya.MFnNurbsCurve(src_obj).copy(src_obj, target_obj)
    elif shape_type == 'nurbsSurface':
        OpenMaya.MFnNurbsSurface(src_obj).copy(src_obj, target_obj)
    else:
        raise RuntimeError('Unsupported shape type: {}'.format(shape_type))

    after = set(_shapes(transform, no_intermediate=False))
    created = list(after - before)
    if not created:
        raise RuntimeError('Failed to copy shape: {}'.format(shape))
    new_shape = created[0]
    setIndexColor(new_shape, getIndexColor(shape))
    return new_shape


def addIOShape(inputShape):
    shape = str(inputShape)
    if cmds.nodeType(shape) == 'transform':
        targetShape = _shape(shape, no_intermediate=True)
    else:
        targetShape = shape
    if not targetShape:
        return None
    targetTr = _parent(targetShape)
    ioShape = copyShapeToTransform(targetShape, targetTr)
    if cmds.objExists(ioShape + '.intermediateObject'):
        cmds.setAttr(ioShape + '.intermediateObject', 1)
    return ioShape


# -----------------------------------------------------------------------------
# Transform state helper - cmds replacement for the old PyMEL TransformKeep
# -----------------------------------------------------------------------------

class TransformKeep(object):
    def __init__(self, inputTarget):
        self.target = _long(str(inputTarget))
        self.t = _get_vec3(self.target, 'translate')
        self.r = _get_vec3(self.target, 'rotate')
        self.s = _get_vec3(self.target, 'scale')
        self.sh = _get_vec3(self.target, 'shear')
        self.rotatePivot = _get_vec3(self.target, 'rotatePivot')
        self.scalePivot = _get_vec3(self.target, 'scalePivot')
        self.rotatePivotTranslate = _get_vec3(self.target, 'rotatePivotTranslate')
        self.scalePivotTranslate = _get_vec3(self.target, 'scalePivotTranslate')
        self.parent = _parent(self.target)
        self.cons = []

    def _set_values(self, node):
        _set_vec3(node, 'translate', self.t)
        _set_vec3(node, 'rotate', self.r)
        _set_vec3(node, 'scale', self.s)
        _set_vec3(node, 'shear', self.sh)
        _set_vec3(node, 'rotatePivot', self.rotatePivot)
        _set_vec3(node, 'scalePivot', self.scalePivot)
        _set_vec3(node, 'rotatePivotTranslate', self.rotatePivotTranslate)
        _set_vec3(node, 'scalePivotTranslate', self.scalePivotTranslate)

    def setToDefault(self):
        # Cache and disconnect incoming transform connections first.
        self.cons = _incoming_connections(self.target)
        for src, dst in self.cons:
            _safe_disconnect(src, dst)

        self.target = _world_parent(self.target)
        _set_vec3(self.target, 'translate', (0.0, 0.0, 0.0))
        _set_vec3(self.target, 'rotate', (0.0, 0.0, 0.0))
        _set_vec3(self.target, 'scale', (1.0, 1.0, 1.0))
        _set_vec3(self.target, 'shear', (0.0, 0.0, 0.0))
        setPivotZero(self.target)

    def setToOrig(self):
        self.target = _parent_to(self.target, self.parent)
        self._set_values(self.target)
        for src, old_dst in self.cons:
            suffix = _attr_suffix(old_dst)
            new_dst = self.target + '.' + suffix if suffix else None
            if new_dst:
                _safe_connect(src, new_dst, force=True)

    def setToOther(self, inputOther):
        other = _long(str(inputOther))
        other = _parent_to(other, self.parent)
        self._set_values(other)

        # Copy the original object's incoming connections to matching attrs.
        source_connections = _incoming_connections(self.target)
        for src, old_dst in source_connections:
            suffix = _attr_suffix(old_dst)
            if not suffix:
                continue
            new_dst = other + '.' + suffix
            _safe_connect(src, new_dst, force=True)
        return other


# -----------------------------------------------------------------------------
# Geometry helpers
# -----------------------------------------------------------------------------

def addAttr(target, **options):
    target = str(target)
    attrName = options.get('ln', options.get('longName', ''))
    channelBox = bool(options.pop('cb', options.pop('channelBox', False)))
    keyable = bool(options.pop('k', options.pop('keyable', False)))

    if attrName and cmds.attributeQuery(attrName, node=target, exists=True):
        return None
    cmds.addAttr(target, **options)
    if attrName:
        if channelBox:
            cmds.setAttr(target + '.' + attrName, edit=True, channelBox=True)
        elif keyable:
            cmds.setAttr(target + '.' + attrName, edit=True, keyable=True)
    return attrName


def setGeometryMatrixToTarget(inputGeo, inputMatrixTarget):
    try:
        if isinstance(inputMatrixTarget, str) and cmds.objExists(inputMatrixTarget):
            targetMatrix = listToMatrix(cmds.xform(inputMatrixTarget, q=True, ws=True, matrix=True))
        else:
            targetMatrix = listToMatrix(inputMatrixTarget)
    except Exception:
        targetMatrix = listToMatrix(inputMatrixTarget)

    geo = str(inputGeo)
    geoShapes = _shapes(geo, no_intermediate=False)
    geoMatrix = listToMatrix(cmds.xform(geo, q=True, ws=True, matrix=True))

    for shape in list(geoShapes):
        if _get_bool_attr(shape + '.intermediateObject', False):
            try:
                cmds.delete(shape)
            except Exception:
                pass

    geoShapes = _shapes(geo, no_intermediate=False)
    for geoShape in geoShapes:
        shape_type = cmds.nodeType(geoShape)
        if shape_type not in ('nurbsCurve', 'nurbsSurface', 'mesh'):
            continue

        cmds.select(geoShape, replace=True)
        try:
            cmds.CreateCluster()
            cmds.select(geoShape, replace=True)
            cmds.DeleteHistory()
        except Exception:
            pass

        origShape = addIOShape(geoShape)
        if not origShape:
            continue

        if cmds.nodeType(origShape) == 'mesh':
            outputAttr = 'outMesh'
            inputAttr = 'inMesh'
        else:
            outputAttr = 'local'
            inputAttr = 'create'

        trGeo = cmds.createNode('transformGeometry')
        cmds.connectAttr(origShape + '.' + outputAttr, trGeo + '.inputGeometry', force=True)
        cmds.connectAttr(trGeo + '.outputGeometry', geoShape + '.' + inputAttr, force=True)

        transform_matrix = geoMatrix * targetMatrix.inverse()
        cmds.setAttr(trGeo + '.transform', *matrixToList(transform_matrix), type='matrix')

        cmds.select(geoShape, replace=True)
        try:
            cmds.DeleteHistory()
        except Exception:
            pass

    cmds.xform(geo, ws=True, matrix=matrixToList(targetMatrix))


def getSourceConnection(inputTrg, inputSrc):
    src = str(inputSrc)
    trg = str(inputTrg)
    for srcCon, dstCon in _incoming_connections(src):
        suffix = _attr_suffix(dstCon)
        if not suffix:
            continue
        if cmds.nodeType(src) == 'joint' and cmds.nodeType(trg) == 'transform':
            suffix = suffix.replace('jointOrient', 'rotate')
        new_dst = trg + '.' + suffix
        _safe_connect(srcCon, new_dst, force=True)


def getRedshiftMeshParameter(meshGrp):
    nodes = _descendants(meshGrp) + [str(meshGrp)]
    result = []
    for node in nodes:
        cons = cmds.listConnections(node, source=False, destination=True,
                                    type='RedshiftMeshParameters') or []
        for con in cons:
            if con not in result:
                result.append(con)
    return result


# -----------------------------------------------------------------------------
# GPU cache
# -----------------------------------------------------------------------------

def createGpuCache(inputTarget, targetName=None):
    """Create the lightweight viewport GPU cache used by the proxy transform.

    Maya 2024 compatibility note:
    GPU Cache viewport colors are most reliable when the cached geometry uses
    simple Maya Lambert/Phong materials.  Redshift/standardSurface networks are
    therefore *not* copied directly to the temporary cache geometry.  Instead,
    each source shadingEngine is flattened to a temporary Lambert carrying the
    source shader's current display/base color, and those Lambert materials are
    written into the GPU cache.  The render-time .rs proxy is handled separately.
    """

    def getSeparatedGroupsByShadingEngines(target):
        meshes = _descendants(target, node_type='mesh')
        direct_shape = _shape(target, types=('mesh',), no_intermediate=True)
        if direct_shape and direct_shape not in meshes:
            meshes.append(direct_shape)

        data = {}
        for mesh in meshes:
            engines = cmds.listConnections(mesh, source=False, destination=True,
                                           type='shadingEngine') or []
            if not engines:
                engines = ['initialShadingGroup']
            # Match the legacy tool: one cache piece per primary SG.
            engine = engines[0]
            data.setdefault(engine, []).append(mesh)
        return data

    def cleanMeshes(meshes):
        cleaned = []
        for mesh in meshes:
            if _get_bool_attr(mesh + '.intermediateObject', False):
                try:
                    cmds.delete(mesh)
                except Exception:
                    pass
            else:
                cleaned.append(mesh)
        return cleaned

    def createCombinedMesh(meshes):
        polyUnite = cmds.createNode('polyUnite')
        newShape = cmds.createNode('mesh')
        newTr = _parent(newShape)
        cmds.connectAttr(polyUnite + '.output', newShape + '.inMesh', force=True)
        for i, mesh in enumerate(meshes):
            cmds.connectAttr(mesh + '.outMesh', '{}.inputPoly[{}]'.format(polyUnite, i), force=True)
            cmds.connectAttr(mesh + '.worldMatrix[0]', '{}.inputMat[{}]'.format(polyUnite, i), force=True)
        cmds.sets(newShape, edit=True, forceElement='initialShadingGroup')
        return newTr

    def _rgb_from_attr(attr):
        if not attr or not cmds.objExists(attr):
            return None
        try:
            value = cmds.getAttr(attr)
            if isinstance(value, (list, tuple)) and value and isinstance(value[0], (list, tuple)):
                value = value[0]
            if isinstance(value, (list, tuple)) and len(value) >= 3:
                return tuple(max(0.0, min(1.0, float(v))) for v in value[:3])
        except Exception:
            pass
        return None

    def _source_shader_color(shading_engine):
        """Best-effort viewport color from the SG's surface shader."""
        if not cmds.objExists(shading_engine):
            return (0.5, 0.5, 0.5)

        shaders = cmds.listConnections(shading_engine + '.surfaceShader',
                                       source=True, destination=False) or []
        if not shaders:
            return (0.5, 0.5, 0.5)

        shader = shaders[0]
        # Cover Maya + common Redshift material generations.
        candidates = [
            'base_color', 'baseColor',
            'diffuse_color', 'diffuseColor',
            'color', 'outColor'
        ]
        for name in candidates:
            if cmds.attributeQuery(name, node=shader, exists=True):
                rgb = _rgb_from_attr(shader + '.' + name)
                if rgb is not None:
                    return rgb

        return (0.5, 0.5, 0.5)

    def _make_viewport_lambert(shading_engine, temp_nodes):
        color = _source_shader_color(shading_engine)
        lambert = cmds.shadingNode('lambert', asShader=True,
                                   name='pingoViewportLambert#')
        sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True,
                       name='pingoViewportLambertSG#')
        cmds.connectAttr(lambert + '.outColor', sg + '.surfaceShader', force=True)
        cmds.setAttr(lambert + '.color', color[0], color[1], color[2], type='double3')
        if cmds.objExists(lambert + '.diffuse'):
            cmds.setAttr(lambert + '.diffuse', 1.0)
        temp_nodes.extend([lambert, sg])
        return sg

    target = str(inputTarget)
    sceneName = cmds.file(q=True, sceneName=True)
    if not sceneName:
        raise RuntimeError('Please save the Maya scene before creating a GPU cache.')

    proxydir = os.path.join(os.path.dirname(sceneName), 'proxy')
    makeFolder(proxydir)
    if not targetName:
        targetName = _short(target).replace('|', '_').replace(':', '_')

    transformKeep = TransformKeep(target)
    transformKeep.setToDefault()
    target = transformKeep.target

    combinedGrp = None
    temp_nodes = []
    try:
        meshesDict = getSeparatedGroupsByShadingEngines(target)
        combinedMeshes = []

        for engine, meshes in meshesDict.items():
            meshes = cleanMeshes(meshes)
            if not meshes:
                continue

            combinedMesh = createCombinedMesh(meshes)
            combinedMeshes.append(combinedMesh)

            # For viewport only: bake the source shader's base/display color into
            # a simple Lambert that Maya GPU Cache can store and display reliably.
            viewport_sg = _make_viewport_lambert(engine, temp_nodes)
            combinedShape = _shape(combinedMesh, types=('mesh',), no_intermediate=True)
            cmds.sets(combinedShape or combinedMesh, edit=True, forceElement=viewport_sg)

        if not combinedMeshes:
            raise RuntimeError('No renderable mesh found under {}'.format(target))

        combinedGrp = cmds.group(empty=True, name='pingoGpuCache_TMP#')
        cmds.parent(combinedMeshes, combinedGrp)

        abcPath = cmds.gpuCache(
            combinedGrp,
            startTime=1,
            endTime=1,
            optimize=True,
            optimizationThreshold=1000,
            # Critical for viewport color in Maya 2024.
            writeMaterials=True,
            dataFormat='ogawa',
            directory=proxydir,
            fileName=targetName,
            saveMultipleFiles=False
        )[0]
    finally:
        transformKeep.setToOrig()
        if combinedGrp and cmds.objExists(combinedGrp):
            try:
                cmds.delete(combinedGrp)
            except Exception:
                pass
        # Any temporary Lambert/SG nodes not removed with the group are cleanup-only.
        for node in temp_nodes:
            if cmds.objExists(node):
                try:
                    cmds.delete(node)
                except Exception:
                    pass

    gpuCacheShape = cmds.createNode('gpuCache')
    cmds.setAttr(gpuCacheShape + '.cacheFileName', abcPath, type='string')
    gpuCacheTr = _parent(gpuCacheShape)
    gpuCacheTr = cmds.rename(gpuCacheTr, _node_only(target) + '_gpu')
    gpuCacheShape = _shape(gpuCacheTr, types=('gpuCache',), no_intermediate=False)
    if gpuCacheShape:
        cmds.rename(gpuCacheShape, _short(gpuCacheTr) + 'Shape')
    gpuCacheTr = transformKeep.setToOther(gpuCacheTr)
    return gpuCacheTr


# -----------------------------------------------------------------------------
# Redshift proxy
# -----------------------------------------------------------------------------

def createRedshiftProxy(inputTarget, targetName=None):
    """Create a Redshift proxy while preserving embedded shader/color data.

    Maya 2024 / Redshift notes:
      * Use Redshift's native `rsProxy` command for the actual .rs export.
        The old Maya 2020 tool did this through PyMEL (`pymel.core.rsProxy`).
      * Maya `standardSurface` is not supported by Redshift proxy export in some
        Redshift versions, so any standardSurface feeding the selected object's
        shadingEngine is temporarily replaced with a RedshiftStandardMaterial.
      * The base-color connection (or constant value) is copied to that temporary
        Redshift material so rsUserDataColor / condition / texture networks keep
        driving the color during export.
      * The original scene shading network is restored immediately afterwards.
    """
    target = str(inputTarget)
    sceneName = cmds.file(q=True, sceneName=True)
    if not sceneName:
        raise RuntimeError('Please save the Maya scene before creating Redshift proxies.')

    if not _ensure_plugin('redshift4maya', required=True):
        raise RuntimeError('Redshift for Maya is not loaded.')

    proxydir = os.path.join(os.path.dirname(sceneName), 'proxy')
    makeFolder(proxydir)

    if not targetName:
        targetName = _short(target).replace('|', '_').replace(':', '_')
    proxyPath = os.path.join(proxydir, '{}.rs'.format(targetName))

    transformKeep = TransformKeep(target)
    transformKeep.setToDefault()
    target = transformKeep.target

    def _first_existing_attr(node, names):
        for name in names:
            if cmds.attributeQuery(name, node=node, exists=True):
                return node + '.' + name
        return None

    def _copy_or_connect_color(src_attr, dst_attr):
        """Copy the incoming connection when possible, otherwise copy RGB value."""
        if not src_attr or not dst_attr:
            return
        incoming = cmds.listConnections(src_attr, source=True, destination=False,
                                        plugs=True) or []
        if incoming:
            try:
                cmds.connectAttr(incoming[0], dst_attr, force=True)
                return
            except Exception as exc:
                print('Proxy color connection copy failed: {} -> {} ({})'.format(
                    incoming[0], dst_attr, exc))
        try:
            value = cmds.getAttr(src_attr)
            if isinstance(value, (list, tuple)) and value and isinstance(value[0], (list, tuple)):
                value = value[0]
            if isinstance(value, (list, tuple)) and len(value) >= 3:
                cmds.setAttr(dst_attr, value[0], value[1], value[2], type='double3')
        except Exception as exc:
            print('Proxy color value copy failed: {} -> {} ({})'.format(
                src_attr, dst_attr, exc))

    def _copy_scalar(src_attr, dst_attr):
        if not src_attr or not dst_attr:
            return
        incoming = cmds.listConnections(src_attr, source=True, destination=False,
                                        plugs=True) or []
        if incoming:
            try:
                cmds.connectAttr(incoming[0], dst_attr, force=True)
                return
            except Exception:
                pass
        try:
            cmds.setAttr(dst_attr, cmds.getAttr(src_attr))
        except Exception:
            pass

    # Collect SGs used by the target hierarchy.
    target_meshes = _descendants(target, node_type='mesh')
    direct_shape = _shape(target, types=('mesh',), no_intermediate=True)
    if direct_shape and direct_shape not in target_meshes:
        target_meshes.append(direct_shape)

    shading_engines = []
    for mesh in target_meshes:
        for sg in cmds.listConnections(mesh, source=False, destination=True,
                                       type='shadingEngine') or []:
            if sg not in shading_engines:
                shading_engines.append(sg)

    # Temporarily replace unsupported standardSurface materials with an RS material.
    temp_shader_swaps = []
    temp_nodes = []
    for sg in shading_engines:
        sg_surface = sg + '.surfaceShader'
        src_plugs = cmds.listConnections(sg_surface, source=True, destination=False,
                                         plugs=True) or []
        if not src_plugs:
            continue

        original_surface_plug = src_plugs[0]
        shader = original_surface_plug.split('.', 1)[0]
        if cmds.nodeType(shader) != 'standardSurface':
            continue

        try:
            rs_shader = cmds.shadingNode('RedshiftStandardMaterial', asShader=True,
                                         name='pingoProxyTmpRSStandard#')
        except Exception:
            # Older Redshift versions may only have RedshiftMaterial.
            rs_shader = cmds.shadingNode('RedshiftMaterial', asShader=True,
                                         name='pingoProxyTmpRSMaterial#')
        temp_nodes.append(rs_shader)

        # Resolve attribute names dynamically because they differ between
        # Redshift material generations/versions.
        src_base = _first_existing_attr(shader, ['baseColor'])
        dst_base = _first_existing_attr(rs_shader, [
            'base_color', 'baseColor', 'diffuse_color', 'diffuseColor', 'color'
        ])
        _copy_or_connect_color(src_base, dst_base)

        src_rough = _first_existing_attr(shader, ['specularRoughness'])
        dst_rough = _first_existing_attr(rs_shader, [
            'refl_roughness', 'reflection_roughness', 'specular_roughness',
            'specularRoughness'
        ])
        _copy_scalar(src_rough, dst_rough)

        src_metal = _first_existing_attr(shader, ['metalness'])
        dst_metal = _first_existing_attr(rs_shader, [
            'metalness', 'metalness_weight', 'metallic'
        ])
        _copy_scalar(src_metal, dst_metal)

        try:
            cmds.disconnectAttr(original_surface_plug, sg_surface)
            # Redshift material shaders expose outColor in Maya.
            cmds.connectAttr(rs_shader + '.outColor', sg_surface, force=True)
            temp_shader_swaps.append((sg_surface, original_surface_plug,
                                      rs_shader + '.outColor'))
            print('Proxy export temporary shader: {} -> {}'.format(shader, rs_shader))
        except Exception as exc:
            cmds.warning('Could not temporarily replace {} for proxy export: {}'.format(
                shader, exc))

    try:
        cmds.select(target, replace=True)

        # IMPORTANT: the Maya 2020 tool exported through Redshift's rsProxy
        # command after the file-translator call.  This is the exporter that
        # embeds Redshift materials/shaders into the .rs file.
        if hasattr(cmds, 'rsProxy'):
            cmds.rsProxy(fp=proxyPath, sl=True)
        else:
            # Fallback if the command is not exposed through maya.cmds.
            import maya.mel as mel
            mel.eval('rsProxy -fp "{}" -sl;'.format(proxyPath.replace('\\', '/')))

    finally:
        # Restore original SG surfaceShader connections.
        for sg_surface, original_plug, temp_plug in reversed(temp_shader_swaps):
            try:
                if cmds.isConnected(temp_plug, sg_surface):
                    cmds.disconnectAttr(temp_plug, sg_surface)
            except Exception:
                pass
            try:
                if cmds.objExists(original_plug) and cmds.objExists(sg_surface):
                    cmds.connectAttr(original_plug, sg_surface, force=True)
            except Exception as exc:
                cmds.warning('Could not restore shader connection {} -> {}: {}'.format(
                    original_plug, sg_surface, exc))

        for node in temp_nodes:
            try:
                if cmds.objExists(node):
                    cmds.delete(node)
            except Exception:
                pass

        transformKeep.setToOrig()

    # Build the normal Maya proxy placeholder network.
    newMeshShape = cmds.createNode('mesh')
    rsProxyNode = cmds.createNode('RedshiftProxyMesh')
    if cmds.objExists(rsProxyNode + '.fileName'):
        cmds.setAttr(rsProxyNode + '.fileName', proxyPath, type='string')
    cmds.connectAttr(rsProxyNode + '.outMesh', newMeshShape + '.inMesh', force=True)

    newTransform = _parent(newMeshShape)
    newTransform = cmds.rename(newTransform, _node_only(target) + '_rsProxy')
    newMeshShape = _shape(newTransform, types=('mesh',), no_intermediate=True)
    rsProxyNode = cmds.rename(rsProxyNode, _short(newTransform) + 'Shape')

    # Keep a Maya SG assignment on the placeholder as well. This is not what
    # stores the embedded proxy materials, but it makes the proxy behave like
    # the old tool in Maya/Hypershade and is useful for scene-material override.
    if shading_engines and newMeshShape:
        try:
            cmds.sets(newMeshShape, edit=True, forceElement=shading_engines[0])
        except Exception as exc:
            print('Proxy placeholder shader assignment skipped: {}'.format(exc))

    newTransform = transformKeep.setToOther(newTransform)
    return newTransform


# -----------------------------------------------------------------------------
# Main actions
# -----------------------------------------------------------------------------

def convert_proxy(*_):
    print('Convert to Proxy')
    sels = _selected_transforms()
    if not sels:
        cmds.warning('Select one or more transform objects.')
        return

    # Normalize selected object transforms around their pivot, matching the old tool.
    normalized = []
    for sel in sels:
        if not cmds.objExists(sel):
            continue
        pivotMtx = getPivotWorldMatrix(sel)
        tr = cmds.createNode('transform', name='pingoPivot_TMP#')
        cmds.xform(tr, ws=True, matrix=matrixToList(pivotMtx))
        if _shape(sel):
            cmds.select(sel, replace=True)
            try:
                cmds.DeleteHistory()
            except Exception:
                pass
            setGeometryMatrixToTarget(sel, tr)
        setMatrixPreventChildren(sel, tr)
        cmds.delete(tr)
        setPivotZero(sel)
        normalized.append(_long(sel))
    sels = normalized

    scenePath = cmds.file(q=True, sceneName=True)
    if not scenePath:
        cmds.warning('Please save the Maya scene before converting proxies.')
        return

    origdirPath = os.path.join(ntpath.split(scenePath)[0], 'orig')
    proxydirPath = os.path.join(ntpath.split(scenePath)[0], 'proxy')
    makeFolder(origdirPath)
    makeFolder(proxydirPath)

    rsProxyTrs = []

    for sel in list(sels):
        if not cmds.objExists(sel):
            continue

        selP = _parent(sel)
        children = _descendants(sel, node_type='mesh')
        if not children:
            continue

        targetChildren = []
        for child in list(children):
            if not isVisible(child):
                try:
                    cmds.delete(child)
                except Exception:
                    pass
            else:
                targetChildren.append(child)
        if not targetChildren:
            continue

        selName = _short(sel)
        safe_name = sel.replace('|', '_').replace(':', '_').lstrip('_')
        origExportPath = os.path.join(origdirPath, safe_name + '.mb')

        if os.path.exists(origExportPath):
            shutil.copy2(origExportPath, getBackupPath(origExportPath))

        _set_string_attr(sel, 'origName', sel)
        if selP:
            sel = _world_parent(sel)

        meshParams = getRedshiftMeshParameter(sel)
        if meshParams:
            print('Redshift mesh parameters:', meshParams)

        cmds.select(sel, replace=True)
        cmds.file(origExportPath, force=True, options='v=0', type='mayaBinary',
                  preserveReferences=True, exportSelected=True)

        rsProxyTr = createRedshiftProxy(sel)
        cmds.refresh()
        _set_string_attr(rsProxyTr, 'origObjectPath', origExportPath)

        # Keep the .rs path on the proxy transform itself.
        # This makes Select/Fix Proxy robust even if the outMesh -> inMesh
        # connection is later lost or duplicated.
        proxy_file = _proxy_file_from_transform(rsProxyTr)
        if proxy_file:
            _set_string_attr(rsProxyTr, 'pingoProxyFile', proxy_file)

        subdivisionValues = []
        for child in targetChildren:
            if cmds.objExists(child + '.displaySmoothMesh'):
                subdivisionValues.append((child, cmds.getAttr(child + '.displaySmoothMesh')))

        cmds.select(sel, replace=True)
        try:
            cmds.displaySmoothness(divisionsU=0, divisionsV=0,
                                   pointsWire=4, pointsShaded=1, polygonObject=1)
        except Exception:
            pass

        gpuCacheTr = createGpuCache(sel)
        gpuShape = _shape(gpuCacheTr, types=('gpuCache',), no_intermediate=False)
        if gpuShape:
            try:
                cmds.gpuCache(gpuShape, edit=True, refresh=True)
            except Exception:
                pass

        for child, smooth_val in subdivisionValues:
            if cmds.objExists(child + '.displaySmoothMesh'):
                try:
                    cmds.setAttr(child + '.displaySmoothMesh', smooth_val)
                except Exception:
                    pass
        cmds.refresh()

        gpuShape = _shape(gpuCacheTr, types=('gpuCache',), no_intermediate=False)
        if gpuShape:
            cmds.parent(gpuShape, rsProxyTr, add=True, shape=True)
        if cmds.objExists(gpuCacheTr):
            cmds.delete(gpuCacheTr)

        if selP and cmds.objExists(selP):
            rsProxyTr = _parent_to(rsProxyTr, selP)

        getSourceConnection(rsProxyTr, sel)

        if cmds.objExists(sel):
            cmds.delete(sel)
        rsProxyTr = cmds.rename(rsProxyTr, selName)

        # Set viewport displayMode on the connected RedshiftProxyMesh node.
        renderMesh = _shape(rsProxyTr, types=('mesh',), no_intermediate=True)
        if renderMesh:
            proxyNodes = cmds.listConnections(renderMesh + '.inMesh', source=True,
                                              destination=False,
                                              type='RedshiftProxyMesh') or []
            for proxyNode in proxyNodes:
                if cmds.objExists(proxyNode + '.displayMode'):
                    try:
                        cmds.setAttr(proxyNode + '.displayMode', 3)
                    except Exception:
                        pass

        # Normalize shape names.
        for child in _shapes(rsProxyTr, no_intermediate=False):
            try:
                if cmds.nodeType(child) == 'mesh':
                    cmds.rename(child, _short(rsProxyTr) + 'Shape')
                elif cmds.nodeType(child) == 'gpuCache':
                    cmds.rename(child, _short(rsProxyTr) + '_gpuShape')
            except Exception:
                pass

        rsProxyTrs.append(rsProxyTr)
        print('done! {}'.format(rsProxyTr))

    if rsProxyTrs:
        cmds.select(rsProxyTrs, replace=True)


def _unique_namespace(base='sceneOptimizeElement'):
    namespace = base
    index = 1
    while cmds.namespace(exists=namespace):
        namespace = '{}{}'.format(base, index)
        index += 1
    return namespace


def _top_transforms_in_namespace(namespace):
    all_transforms = cmds.ls(namespace + ':*', type='transform', long=True) or []
    result = []
    for node in all_transforms:
        p = _parent(node)
        if not p or not _short(p).startswith(namespace + ':'):
            result.append(node)
    return result


def convert_orig(*_):
    print('Convert to Orig')
    targets = _selected_transforms()
    if not targets:
        cmds.warning('Select one or more proxy transforms.')
        return

    for target in list(targets):
        if not cmds.objExists(target) or not cmds.attributeQuery('origObjectPath', node=target, exists=True):
            continue

        origObjectPath = _get_string_attr(target, 'origObjectPath')
        if not origObjectPath or not os.path.exists(origObjectPath):
            cmds.warning('Original file not found: {}'.format(origObjectPath))
            continue

        namespace = _unique_namespace('sceneOptimizeElement')
        cmds.file(origObjectPath, i=True, type='mayaBinary', ignoreVersion=True,
                  returnNewNodes=False, mergeNamespacesOnClash=False,
                  namespace=namespace, options='v=0;', preserveReferences=True)
        cmds.refresh()

        topTrNodes = _top_transforms_in_namespace(namespace)
        if not topTrNodes:
            cmds.warning('No imported root transform found in namespace {}'.format(namespace))
            continue
        topTrNode = topTrNodes[0]

        targetName = _short(target)
        trKeep = TransformKeep(target)
        topTrNode = trKeep.setToOther(topTrNode)

        # Give the root a unique temporary name so it can be found after namespace merge.
        token = '__PINGO_IMPORTED_ROOT_{}__'.format(uuid.uuid4().hex[:10])
        topTrNode = cmds.rename(topTrNode, namespace + ':' + token)

        try:
            cmds.namespace(setNamespace=':')
            cmds.namespace(removeNamespace=namespace, mergeNamespaceWithRoot=True)
        except Exception as exc:
            cmds.warning('Namespace cleanup failed: {}'.format(exc))

        merged = cmds.ls(token, long=True) or cmds.ls('*' + token + '*', type='transform', long=True) or []
        if merged:
            topTrNode = merged[0]
            try:
                topTrNode = cmds.rename(topTrNode, targetName)
            except Exception:
                pass

        try:
            cmds.delete(target)
        except Exception as exc:
            print(exc)


def getTopTransformNodes():
    result = []
    for tr in cmds.ls(type='transform', long=True) or []:
        if not _parent(tr):
            result.append(tr)
    return result


def replace_obj(*_):
    print('Replace Object')
    sels = _selected_transforms()
    if len(sels) < 2:
        cmds.warning('Select the source object first, then one or more objects to replace.')
        return

    ctl = sels[0]
    others = sels[1:]
    duObjs = [ctl]

    for other in others:
        duCtl = cmds.duplicate(ctl, returnRootsOnly=True)[0]
        setMatrixToTarget(getPivotWorldMatrix(other), duCtl)
        otherName = _short(other)
        otherP = _parent(other)
        cmds.delete(other)
        if otherP and cmds.objExists(otherP):
            duCtl = _parent_to(duCtl, otherP)
        duCtl = cmds.rename(duCtl, otherName)
        duObjs.append(duCtl)

    cmds.select(duObjs, replace=True)


def setMatrixToTarget(mtxValue, inputTarget, **options):
    mtx = listToMatrix(mtxValue)
    target = str(inputTarget)
    pcp = bool(options.get('pcp', False))

    if _shape(target) and pcp:
        setGeometryMatrixToTarget(target, mtxValue)

    childrenAndMtxInfos = []
    if pcp:
        for child in cmds.listRelatives(target, children=True, type='transform', fullPath=True) or []:
            childrenAndMtxInfos.append((child, cmds.xform(child, q=True, ws=True, matrix=True)))

    # The old script had special joint math depending on helpers that were not
    # included in the source. For normal transform/proxy replacement, world
    # matrix assignment is equivalent and avoids that broken dependency.
    cmds.xform(target, ws=True, matrix=matrixToList(mtx))

    if pcp:
        for child, childMtx in childrenAndMtxInfos:
            if cmds.objExists(child):
                cmds.xform(child, ws=True, matrix=childMtx)
    setPivotZero(target)


def _proxy_nodes_for_transform(transform):
    """Return RedshiftProxyMesh nodes currently feeding mesh shapes under transform."""
    result = []
    if not transform or not cmds.objExists(transform):
        return result

    for shape in _shapes(transform, no_intermediate=False):
        if cmds.nodeType(shape) != 'mesh':
            continue
        nodes = cmds.listConnections(shape + '.inMesh', source=True,
                                     destination=False) or []
        for node in nodes:
            try:
                if cmds.nodeType(node) == 'RedshiftProxyMesh' and node not in result:
                    result.append(node)
            except Exception:
                pass
    return result


def _proxy_file_from_node(proxyNode):
    if not proxyNode or not cmds.objExists(proxyNode):
        return ''
    if not cmds.attributeQuery('fileName', node=proxyNode, exists=True):
        return ''
    try:
        return cmds.getAttr(proxyNode + '.fileName') or ''
    except Exception:
        return ''


def _proxy_file_from_transform(transform):
    """Get the source .rs path even when possible connections are partially broken."""
    if not transform or not cmds.objExists(transform):
        return ''

    if cmds.attributeQuery('pingoProxyFile', node=transform, exists=True):
        value = _get_string_attr(transform, 'pingoProxyFile')
        if value:
            return value

    for proxyNode in _proxy_nodes_for_transform(transform):
        value = _proxy_file_from_node(proxyNode)
        if value:
            return value

    # Legacy/current proxies may only have origObjectPath.  The .rs file is
    # normally in the sibling /proxy folder and named after the transform.
    if cmds.attributeQuery('origObjectPath', node=transform, exists=True):
        orig_path = _get_string_attr(transform, 'origObjectPath')
        if orig_path:
            scene_dir = os.path.dirname(os.path.dirname(orig_path))
            proxy_dir = os.path.join(scene_dir, 'proxy')
            short_name = _short(transform).replace(':', '_')
            expected = os.path.join(proxy_dir, short_name + '.rs')
            if os.path.exists(expected):
                return expected

            # Namespace/full-path differences can make the exact name differ.
            # Fall back to any matching basename after basic sanitizing.
            if os.path.isdir(proxy_dir):
                wanted = short_name.lower()
                for name in os.listdir(proxy_dir):
                    if not name.lower().endswith('.rs'):
                        continue
                    stem = os.path.splitext(name)[0].lower()
                    if stem == wanted or stem.endswith('_' + wanted):
                        return os.path.join(proxy_dir, name)
    return ''


def _find_proxy_node_by_file(proxy_file):
    if not proxy_file:
        return None
    wanted = os.path.normcase(os.path.normpath(proxy_file))
    for node in cmds.ls(type='RedshiftProxyMesh') or []:
        value = _proxy_file_from_node(node)
        if not value:
            continue
        if os.path.normcase(os.path.normpath(value)) == wanted:
            return node
    return None


def _candidate_proxy_transforms():
    """Find proxy transforms, including proxies whose Redshift connection is broken."""
    targets = []

    # Normal, connected proxies.
    for proxyNode in cmds.ls(type='RedshiftProxyMesh') or []:
        plugs = cmds.listConnections(proxyNode + '.outMesh', source=False,
                                     destination=True, plugs=True) or []
        for plug in plugs:
            node = plug.split('.', 1)[0]
            if not cmds.objExists(node):
                continue
            try:
                if cmds.nodeType(node) != 'mesh':
                    continue
            except Exception:
                continue
            tr = _parent(node)
            if tr and tr not in targets:
                targets.append(tr)

    # Broken/disconnected proxies still keep this metadata on the transform.
    for tr in cmds.ls(type='transform', long=True) or []:
        if (cmds.attributeQuery('origObjectPath', node=tr, exists=True) or
                cmds.attributeQuery('pingoProxyFile', node=tr, exists=True)):
            shapes = _shapes(tr, no_intermediate=False)
            if any(cmds.nodeType(s) in ('mesh', 'gpuCache') for s in shapes):
                if tr not in targets:
                    targets.append(tr)

    return targets


def select_proxy(*_):
    """Select only transforms that currently have a live Redshift proxy link.

    Do not infer proxy status from metadata.  A transform is selected only when
    one of its mesh shapes has RedshiftProxyMesh connected into mesh.inMesh.
    """
    print('Select Proxy Object')
    targets = []

    # Check from the destination mesh side.  This is more reliable in Maya 2024
    # than asking RedshiftProxyMesh.outMesh for typed downstream connections.
    for tr in cmds.ls(type='transform', long=True) or []:
        if _proxy_nodes_for_transform(tr):
            targets.append(tr)

    if targets:
        cmds.select(targets, replace=True)
        print('Selected {} fixed proxy object(s).'.format(len(targets)))
    else:
        cmds.select(clear=True)
        cmds.warning('No fixed proxy objects found.')


def _replace_selected_with_first_proxy():
    """Maya-cmds version of the old replace_obj().

    Old tool behavior: first selected proxy is the source; every additional
    selected object is replaced by a duplicate of that source while keeping the
    target object's pivot/world placement and name.
    """
    sels = _selected_transforms()
    if len(sels) < 2:
        return sels

    source = sels[0]
    source_proxy_file = _proxy_file_from_transform(source)
    result = [source]

    for other in sels[1:]:
        if not cmds.objExists(other):
            continue

        other_name = _short(other)
        other_parent = _parent(other)
        target_mtx = getPivotWorldMatrix(other)

        try:
            dup = cmds.duplicate(source, returnRootsOnly=True,
                                 inputConnections=True)[0]
        except Exception:
            dup = cmds.duplicate(source, returnRootsOnly=True)[0]

        # Match the old replace_obj() placement behavior.
        setMatrixToTarget(target_mtx, dup)

        try:
            cmds.delete(other)
        except Exception:
            pass

        if other_parent and cmds.objExists(other_parent):
            try:
                dup = (cmds.parent(dup, other_parent, absolute=True) or [dup])[0]
            except Exception:
                pass

        try:
            dup = cmds.rename(dup, other_name)
        except Exception:
            pass

        if source_proxy_file:
            _set_string_attr(dup, 'pingoProxyFile', source_proxy_file)

        result.append(_long(dup))

    cmds.select(result, replace=True)
    return result


def _ensure_render_mesh(transform):
    mesh = _shape(transform, types=('mesh',), no_intermediate=True)
    if mesh:
        return mesh
    try:
        name = _short(transform).replace(':', '_') + 'Shape'
        return cmds.createNode('mesh', name=name, parent=transform)
    except Exception:
        return None


def _repair_proxy_transform(transform):
    """Ensure one proxy transform has a RedshiftProxyMesh -> mesh.inMesh link."""
    if not transform or not cmds.objExists(transform):
        return False

    mesh = _ensure_render_mesh(transform)
    if not mesh:
        return False

    dst = mesh + '.inMesh'

    # Already connected to a valid Redshift proxy node.
    current = cmds.listConnections(dst, source=True, destination=False) or []
    for node in current:
        try:
            if cmds.nodeType(node) == 'RedshiftProxyMesh':
                proxy_file = _proxy_file_from_node(node)
                if proxy_file:
                    _set_string_attr(transform, 'pingoProxyFile', proxy_file)
                return True
        except Exception:
            pass

    proxy_file = _proxy_file_from_transform(transform)
    proxyNode = _find_proxy_node_by_file(proxy_file)

    # If the connection and node were both lost, recreate the lightweight
    # RedshiftProxyMesh node from the remembered .rs path.
    if not proxyNode and proxy_file and os.path.exists(proxy_file):
        try:
            proxyNode = cmds.createNode('RedshiftProxyMesh')
            if cmds.attributeQuery('fileName', node=proxyNode, exists=True):
                cmds.setAttr(proxyNode + '.fileName', proxy_file, type='string')
        except Exception as exc:
            print('Could not recreate RedshiftProxyMesh for {}: {}'.format(
                transform, exc))
            proxyNode = None

    if not proxyNode:
        return False

    src = proxyNode + '.outMesh'
    try:
        cmds.connectAttr(src, dst, force=True)
    except Exception as exc:
        print('Could not repair {}: {}'.format(transform, exc))
        return False

    if cmds.attributeQuery('displayMode', node=proxyNode, exists=True):
        try:
            cmds.setAttr(proxyNode + '.displayMode', 3)
        except Exception:
            pass

    if proxy_file:
        _set_string_attr(transform, 'pingoProxyFile', proxy_file)
    return True


def fix_proxy(*_):
    """Restore the old Fix Proxy workflow and repair broken proxy links.

    * 2+ objects selected: first selected is the good source and replaces the
      remaining selected objects, matching the Maya 2020 tool's replace_obj().
    * 1 object selected: repair that proxy only.
    * Nothing selected: repair every detected proxy in the scene.
    """
    print('Fix Proxy Connection')

    selected = _selected_transforms()
    if len(selected) >= 2:
        targets = _replace_selected_with_first_proxy()
    elif selected:
        targets = selected
    else:
        targets = _candidate_proxy_transforms()

    if not targets:
        cmds.warning('No proxy objects found to repair.')
        return

    repaired = 0
    failed = []
    for tr in targets:
        if _repair_proxy_transform(tr):
            repaired += 1
        else:
            failed.append(tr)

    if targets:
        valid = [t for t in targets if cmds.objExists(t)]
        if valid:
            cmds.select(valid, replace=True)

    print('Fix Proxy Connection done. Checked {}, OK/repaired {}, failed {}.'.format(
        len(targets), repaired, len(failed)))
    if failed:
        cmds.warning('Could not repair: {}'.format(', '.join(_short(x) for x in failed)))


# -----------------------------------------------------------------------------
# UI
# -----------------------------------------------------------------------------

def show_ui():
    if cmds.window(WINDOW_NAME, exists=True):
        cmds.deleteUI(WINDOW_NAME, window=True)

    window = cmds.window(WINDOW_NAME, title='pingo', iconName='ShortName',
                         widthHeight=(200, 150))
    cmds.columnLayout(adjustableColumn=True)
    cmds.button(label='Convert to Proxy', command=convert_proxy)
    cmds.button(label='Convert to Orig', command=convert_orig)
    cmds.button(label='Select Proxy Object', command=select_proxy)
    cmds.button(label='Fix Proxy Connection', command=fix_proxy)
    cmds.setParent('..')
    cmds.showWindow(window)
    return window


show_ui()
