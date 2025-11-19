import ix
import os

def run(**kwargs):
    print('--------starting shadow setup---------')
    aov_store = create_shadowOcclusion()
    items = get_objects('project://renderPasses','Image',True)
    for i in range(0,len(items)):
        if "_preview" in str(items[i]):
            continue
        elif "_SHADOW" in str(items[i]):
            print('PASS: '+str(items[i]).rsplit('/',1)[0])
            apply_shadows(str(items[i]).rsplit('/',1)[0])
    connect_global_matte(aov_store)

def apply_shadows(context):
    '''
    # If the shadow shaders exist it will add them
    shadowShadingLayer = 'project://material/CLRSL_utility_lightingScene_defaultShadow_lod300/SHADOW_shadingLayer'
    if ix.item_exists( shadowShadingLayer ):
        ix.cmds.AddValue(str(renderPassShadingLayer)+'.children_shading_layers', shadowShadingLayer)
    '''

    if not ix.item_exists(context+'/shadowPassUtils'):
        renderPassGeoGroup = ix.get_item(context+'/'+context.rsplit('/',1)[1]+'_geometry')
        renderPassRaytraceGroup = ix.get_item(context+'/'+context.rsplit('/',1)[1]+'_raytrace')
        render3DLayer = context+'/'+context.rsplit('/',1)[1]+'.layer_3d'

        # fix raytracer
        raytracer_shadow(context+'/',context.rsplit('/',1)[1])

        # We need to create the extra combiners and shading over-rides for the shadow pass to work
        shadowUtilsContext = ix.cmds.CreateContext('shadowPassUtils', "Global", context)

        # Now we need to create the two shaders we need for the assignments
        # pns - removing the generic for now as it's not needed, but can be added back in the future if we do need it
        #shadowGeneric = ix.cmds.CreateObject("shadowCaster_generic", "MaterialDnegGeneric", "Global", shadowUtilsContext)
        shadowHoldout = ix.cmds.CreateObject("shadow_catcher", "MaterialPhysicalShadowCatcher", "Global", shadowUtilsContext)

        # And create the combiners
        receiveShadowsCombiner = ix.cmds.CreateObject("RECIEVE_SHADOWS", "SceneObjectCombiner", "Global", shadowUtilsContext)
        castShadowsCombiner = ix.cmds.CreateObject("CAST_SHADOWS", "SceneObjectCombiner", "Global", shadowUtilsContext)

        # And set up the options we need
        # Firstly to the receive shadows combiner
        ix.cmds.SetValues([receiveShadowsCombiner.get_full_name()+'.cast_shadows'], ["0"])
        ix.cmds.SetValues([receiveShadowsCombiner.get_full_name()+'.override_material'], [shadowHoldout])
        ix.cmds.AddValues([receiveShadowsCombiner.get_full_name()+'.objects'], [renderPassGeoGroup])

        # Then to the cst shadows combiner
        # pns - removing the generic for now as it's not needed, but can be added back in the future if we do need it
        #ix.cmds.SetValues([castShadowsCombiner.get_full_name()+'.override_material'], [shadowGeneric])
        ix.cmds.AddValues([castShadowsCombiner.get_full_name()+'.objects'], [renderPassRaytraceGroup])

        # Then add these to the 3d layer
        ix.cmds.SetValues([render3DLayer+".geometries"], [receiveShadowsCombiner])
        ix.cmds.SetValues([render3DLayer+".shadows"], [castShadowsCombiner])
        ix.cmds.SetValues([render3DLayer+".raytracing"], [castShadowsCombiner])
        ix.cmds.SetValues([render3DLayer+".global_illumination"], [castShadowsCombiner])
        print('INFO: shadow setup created')
    else:
        print('INFO: skipping, shadow setup exists')

def create_shadowOcclusion():
    '''
    creates a new context in material context that will store the shadow_occlusion
    texture and aovStore for dneg_global_matte0 occlusion pass.
    '''
    material_context = 'project://material'
    shadow_context = 'project://material/shadow_occlusion'
    texture_occlusion = 'project://material/shadow_occlusion/shadow_occlusion'
    aovStore = 'project://material/shadow_occlusion/shadow_aovStore'
    if not ix.item_exists(shadow_context):
        shadow_context = ix.cmds.CreateContext("shadow_occlusion", "Global", 
            material_context
        )
    if not ix.item_exists(texture_occlusion):
        shadow_occlusion = ix.cmds.CreateObject("shadow_occlusion",
            "TextureOcclusion", "Global", shadow_context
        )
        ix.cmds.SetValues([shadow_occlusion.get_full_name() + '.radius'],
            ["100"]
        )
        ix.cmds.SetValues([shadow_occlusion.get_full_name() + '.quality'],
            ["32"]
        )
    if not ix.item_exists(aovStore):
        shadow_aovStore = ix.cmds.CreateObject("shadow_aovStore", "AovStore",
            "Global", shadow_context
        )
        ix.cmds.SetValues([shadow_aovStore.get_full_name() + '.input'], 
            ["1", "1", "1"]
        )
        ix.cmds.SetValues([shadow_aovStore.get_full_name() + '.output[0]'],
            ["dneg_global_matte0"]
        )
        ix.cmds.SetTexture([shadow_aovStore.get_full_name() + '.input'], 
            shadow_occlusion.get_full_name()
        )
    return shadow_aovStore

def raytracer_shadow(context,passname):
    #passgroups=['geometry','raytrace','lights']
    groups=[]
    group=ix.get_item(context+passname+'_raytrace').to_object().get_module()

    # check inclusion objects (parent groups)
    contents=ix.api.OfObjectVector()
    group.get_inclusion_objects(contents)

    found=False
    i=0
    for content in contents:
        if passname+'_geometry' in content.get_name():
            print('INFO: geometry still exists, removing from raytrace')
            ix.cmds.RemoveValue([context+passname+"_raytrace.inclusion_items"], [1, i])
            return 0
        i+=1
    print('INFO: geometry not in raytrace')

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

def connect_global_matte(aovStore):
    shadowHoldout = ix.api.OfObjectVector()
    ix.application.get_matching_objects(shadowHoldout,"*shadowReciever_holdout","ProjectItem")
    for i in shadowHoldout:
        ix.cmds.AddValues([str(i) + ".arbitrary_output_variables"],[aovStore])
