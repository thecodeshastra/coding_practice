import ix
import os
from asset_packages.clarisse import api as apkg_api
import dnpath
import dnsitedata
from pipefuncs.stalk import primaryLeaf
from pipetd import utilities
import spider
import spider.base
from collections import defaultdict
from fnmatch import fnmatch
from dnpath import DnRange

_RENDERMATTE_TWIGTYPE_CODE = "elmr"
"""Element twigtype code that rendermattes are published as."""

_SH = spider.getHandler()
"""Spider handler."""

_ONDISK_SITE = dnsitedata.local_site().ondisk_field_name

def get_objects(path,_class='*',recursive=False):
    if path=='':
        path='project://'
    context = ix.get_item(path)
    items = ix.api.OfObjectArray()
    if recursive:
        context.get_all_objects(items)
    else:
        context.get_objects(items)
    if _class=='*':
        return items
    else:
        filtered=[]
        for item in items:
            if item.is_kindof(_class):
                filtered.append(item)
        return filtered

# items = get_objects('project://renderPasses/all_L010_BEAUTY','Image',True)
# layer3d = utilities.get_image_layer3d(items[0])
# source_camera = utilities.get_object_from_layer3d(
#             layer3d,
#             "active_camera"
#         )
# print(source_camera)

def findMatch(rule):
    items = ix.api.OfObjectVector()
    ix.application.get_matching_objects(items, rule)        
    return items

def get_passes(rules, prefix=None):
    if isinstance(rules, str):
        rules = [rules]
    passes = []
    for rule in rules:
        for match in findMatch(rule):
            if match.get_class_name() == "Image":
                img_name = match.get_full_name()
                if prefix and not img_name.startswith(prefix):
                    continue
                passes.append(match.get_full_name())
    return passes

def get_rendermatte_twigs(show=None, stem=None):
    """Query the given show/stem for rendermatte publishes.

    Args:
        show (str): Show name to query from or $SHOW
        stem (str): Stem / Shot name to query from or $SHOT.

    Returns:
        spider.base.DataContainer: Container with the rendermatte
        twigs found for the given show/stem or None, if nothing found.
    """
    show = show or os.getenv("SHOW")
    stem = stem or os.getenv("SHOT")

    twigs = None
    try:
        twigs = _SH["Twig"].all(
            _SH["Stem"]["job"] == show,
            _SH["Stem"]["stemname"] == stem,
            _SH["TwigType"]["code"] == _RENDERMATTE_TWIGTYPE_CODE,
            _SH["Twig"]["job"] == show,
            _SH["Twig"]["transfix_map"].re(".*task:lighting.*"),
            _SH["Twig"]["transfix_map"].re(".*subtask:rendermatte.*"),
            _SH["Stalk"]["job"] == show,
            _SH["Stalk"][_ONDISK_SITE] == "Full",
        )
    except spider.base.NoResultFound:
        # no rendermatte publishes found
        pass
    return twigs

def get_stalk_primary_leaf(stalk):
    """Get the primary leaf of the given stalk.

    Args:
        stalk (spider.base.DataObject): Stalk object we want the
            primary leaf

    Returns:
        spider.base.DataObject: Primary leaf of the given stalk.
    """
    leaf = primaryLeaf(stalk)
    return leaf

def _is_valid_stalk(stalk, statuses=("Approved","Available")):
    """Check whether the provided stalk is "valid".

    By "valid" we mean, Approved and on disk locally.

    Args:
        stalk (spider.base.DataObject["Stalk"]): Spider Stalk object.

    Keyword Args:
        statuses (list(str) or tuple(str)): List of valid review
            status(es) to match the queried stalk with.
            e.g. ``["Approved"]`` or ``["Approved", "Available"]``.
            Defaults to ``("Approved",)``

    Returns:
        bool: True if the stalk is valid.
    """
    return (
        stalk["reviewstatus"] in statuses
        and stalk[_ONDISK_SITE] == "Full"
    )

def get_scene_rendermattes_with_twig(twig):
    """Get rendermatte looks set to any version of the given twig.

    Args:
        twig (spider.base.DataObject): Twig object to compare the scene
            rendermattes against.

    Returns:
        list(list(str)): Versions of the stalks
    """
    twig_file_versions = []
    start_data = 0
    end_data = 0
    
    for stalk in twig.stalks():
        if _is_valid_stalk(stalk):
            leaf = get_stalk_primary_leaf(stalk)
            filepath = leaf["location"]
            if filepath:
                path = dnpath.DnPath(leaf["location"])
                if not path.exists():   # reads file on disk and loads range data
                    return False

                start_data = path.start()
                end_data = path.end()

                twig_file_versions.append(filepath)
        else:
            print("Render matte is not marked Available or Approved")
    
    return twig_file_versions, start_data, end_data

def run(**kwargs):

    ix.cmds.DeleteItems(["project://material/utilityLooks/renderMattes_setup"])

    """
    Checks rendermatte element on server
    If its there and if finds L010 in name or path 
    then it will assign that string to variable filepath
    """
    filepath = "None"

    show = os.getenv("SHOW")
    stem = os.getenv("SHOT")
    Twigs_shot = get_rendermatte_twigs(show, stem)
    path_rendermatte, startFrame, endFrame = get_scene_rendermattes_with_twig(Twigs_shot)

    for i in path_rendermatte:
        if "L010" in i:
            filepath = i

    """
    If it finds the file path then it will do the setup for render matte like creating all the elements
    then it will seach in hotbuild entry comments the layer name defined there will be assigned in matte objects
    and Shading layer to those specific layers"""

    if filepath != "None" :
        
        RM_context = ix.cmds.CreateContext("renderMattes_setup", "Global", "project://material/utilityLooks")

        """Creates camera and setts all the attribute from shot camera
        source_camera is the shot camera
        cam_path is the camera created"""
        source = "project://camera/renderCams/C_shot_renderCam/renderCam/camera"
        cam_shot = get_objects(source, "CameraAlembic")
        source_camera = cam_shot[0]
        # print(source_camera)
        camera = ix.cmds.CreateObject("camera", "CameraPerspectiveAdvanced", "Global", RM_context)
        context = RM_context.get_full_name()
        cam = get_objects(context, "CameraPerspectiveAdvanced")
        cam_Path = cam[0]
        # print(cam_Path)

        cam_Path.get_attribute("parent").set_object(source_camera)
        ix.cmds.SetValues([camera.get_full_name()+'.fit_mode'], ["2"])
        if source_camera.attribute_exists("horizontal_aperture"):
            cam_Path.get_attribute("horizontal_aperture").set_double(
                source_camera.attrs.horizontal_aperture[0]
            )
            cam_Path.get_attribute("vertical_aperture").set_double(
                source_camera.attrs.vertical_aperture[0]
            )
        if source_camera.attribute_exists("focal_length"):
            cam_Path.get_attribute("focal_length").set_double(
                source_camera.attrs.focal_length[0]
            )
        
        """
        Sphere and combiner is created with their attributes set
        with matte material on combier and grp in which combiner is added
        """
        sphere = ix.cmds.CreateObject("sphere", "GeometryPolysphere", "Global", RM_context)
        ix.cmds.SetValues([sphere.get_full_name()+'.cast_shadows'], ["0"])
        ix.cmds.SetValues([sphere.get_full_name()+'.receive_shadows'], ["0"])
        ix.cmds.SetValues([sphere.get_full_name()+'.receive_self_shadows'], ["0"])
        ix.cmds.SetValues([sphere.get_full_name()+'.unseen_by_rays'], ["1"])
        ix.cmds.SetValues([sphere.get_full_name()+'.unseen_by_reflections'], ["1"])
        ix.cmds.SetValues([sphere.get_full_name()+'.unseen_by_refractions'], ["1"])
        ix.cmds.SetValues([sphere.get_full_name()+'.unseen_by_gi'], ["1"])
        ix.cmds.SetValues([sphere.get_full_name()+'.unseen_by_sss'], ["1"])

        matteShader = ix.cmds.CreateObject("combinermatte_srf", "MaterialMatte", "Global", RM_context)

        combiner = ix.cmds.CreateObject("renderMatteCombiner", "SceneObjectCombiner", "Global", RM_context)
        ix.cmds.SetValues([combiner.get_full_name()+'.cast_shadows'], ["0"])
        ix.cmds.SetValues([combiner.get_full_name()+'.receive_shadows'], ["0"])
        ix.cmds.SetValues([combiner.get_full_name()+'.receive_self_shadows'], ["0"])
        ix.cmds.SetValues([combiner.get_full_name()+'.unseen_by_rays'], ["1"])
        ix.cmds.SetValues([combiner.get_full_name()+'.unseen_by_reflections'], ["1"])
        ix.cmds.SetValues([combiner.get_full_name()+'.unseen_by_refractions'], ["1"])
        ix.cmds.SetValues([combiner.get_full_name()+'.unseen_by_gi'], ["1"])
        ix.cmds.SetValues([combiner.get_full_name()+'.unseen_by_sss'], ["1"])
        ix.cmds.AddValues([combiner.get_full_name()+'.objects'], [sphere.get_full_name()])
        ix.cmds.SetParent([combiner.get_full_name()+'.parent'], [camera.get_full_name()], [0])

        #Group which can be used in layer so that we can add in matte object for required layers
        group = ix.cmds.CreateObject("rendermaatte_cmb_grp", "Group", "Global", RM_context)
        ix.cmds.SetValues([group.get_full_name()+'.inclusion_rule[0]'], ["./*Combiner*"])

        """
        Setup for importing file and 
        connecting with camera and 
        recorder and Shading layer"""
        filenode = ix.cmds.CreateObject("INPUT_rendermatte_file", "TextureMapFile", "Global", RM_context)
        ix.cmds.SetValues([filenode.get_full_name()+'.projection'], ["4"])
        ix.cmds.SetValues([filenode.get_full_name()+'.space'], ["1"])
        ix.cmds.SetValues([filenode.get_full_name()+'.object_space'], ["2"])
        ix.cmds.SetValues([filenode.get_full_name()+'.camera'], [camera.get_full_name()])
        ix.cmds.SetValues([filenode.get_full_name()+'.use_texture_aspect_ratio'], ["1"])
        ix.cmds.SetValues([filenode.get_full_name()+'.u_repeat_mode'], ["2"])
        ix.cmds.SetValues([filenode.get_full_name()+'.v_repeat_mode'], ["2"])
        ix.cmds.SetValues([filenode.get_full_name()+'.filename[0]'], [filepath])

        if startFrame == endFrame:
            ix.cmds.SetValues([filenode.get_full_name()+'.sequence_mode'], ["0"])
        else:
            ix.cmds.SetValues([filenode.get_full_name()+'.sequence_mode'], ["1"])
            ix.cmds.SetValues([filenode.get_full_name()+'.start_frame'], [str(startFrame)])
            ix.cmds.SetValues([filenode.get_full_name()+'.end_frame'], [str(endFrame)])
        

        recorder = ix.cmds.CreateObject("channel_reorder", "TextureReorder", "Global", RM_context)
        ix.cmds.SetValues([recorder.get_full_name()+'.channel_order[0]'], ["aaaa"])
        ix.cmds.SetTexture([recorder.get_full_name()+'.input'], filenode.get_full_name())

        SL = ix.cmds.CreateObject("rendermatte_MASTER_SL", "ShadingLayer", "Global", RM_context)
        ix.cmds.AddShadingLayerRule(SL.get_full_name(), 0, ["filter", "", "is_visible", "1"])
        ix.cmds.AddShadingLayerRule(SL.get_full_name(), 1, ["filter", "", "is_visible", "1"])
        ix.cmds.SetShadingLayerRulesProperty(SL.get_full_name(), [0], "filter", [sphere.get_full_name()])
        ix.cmds.SetShadingLayerRulesProperty(SL.get_full_name(), [0], "material", [matteShader.get_full_name()])
        ix.cmds.SetShadingLayerRulesProperty(SL.get_full_name(), [0], "clip_map", [recorder.get_full_name()])
        ix.cmds.SetShadingLayerRulesProperty(SL.get_full_name(), [1], "filter", [combiner.get_full_name()])
        ix.cmds.SetShadingLayerRulesProperty(SL.get_full_name(), [1], "material", [matteShader.get_full_name()])
        ix.cmds.SetShadingLayerRulesProperty(SL.get_full_name(), [1], "clip_map", [recorder.get_full_name()])
    
        """
        It will search in hotbuild entry comments 
        to which layer it needs to be assigned
        """
        prules = str(kwargs.get('element_description', {}).get('comment', '')).split(',')
        #print(prules)
        passesToAddAOVs = get_passes(prules, prefix='project://renderPasses/')
        #print(passesToAddAOVs)
        for j in passesToAddAOVs:
            ix.cmds.AddValues([j+'_matteObjects.inclusion_items'], [group.get_full_name()])
            layerlist = j.split("/")
            layername = layerlist[-1]
            context_pass = "project://renderPasses/"+layername
            shading_layer = get_objects(context_pass,"ShadingLayer")
            shading_layer = shading_layer[0]
            shading_layer_attr = shading_layer.get_attribute(
                "children_shading_layers"
            )
            layer_position = 0
            layers_count = shading_layer_attr.get_value_count(consider_disabled=False)
            
            ix.cmds.AddValues([j+'_shadingLayer.children_shading_layers'], [SL.get_full_name()])
            layers_count += 1
            
            layer_position = layers_count - 1
            
            if layer_position > 0:
                position_list = list(range(layers_count))
                position_list.insert(0, position_list.pop(layer_position))
                ix.cmds.PermuteValues(
                    [
                        j+'_shadingLayer.children_shading_layers'
                    ],
                    position_list,
                )
    else:
        print("Render Matter not found in scene or It is not rendered as L010 or its status is not marked 'Available' or 'Approved' ")

# if __name__ == "__main__":
#     main()