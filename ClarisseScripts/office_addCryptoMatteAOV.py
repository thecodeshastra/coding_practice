import ix
import os
from show_tools import aovFunctions
from pipetd import utilities


def get_all_render_layers():
    render_layers = {}
    all_layers = utilities.get_all_layer3ds()

    """If you want to ignore any render pass just add that layer name in ignore_lists"""
    ignore_layers = ["_preview", "SHADOW", "UTILITY", "MATTE", "LIGHTREF"]

    """If you want to apply DENOISE to only a specific layers just copy that render pass name and paste it in inclusion_layers.
       For example ["vehicle_L010_BEAUTY", "environment_L010_BEAUTY"]"""

    inclusion_layers = []

    for render_pass, layer3d in all_layers.iteritems():
        ignore = False
        for ignore_list in ignore_layers:
            if ignore_list.lower() in render_pass.lower():
                ignore = True

        if len(inclusion_layers) >= 1 and render_pass.split("/")[-1] in inclusion_layers and not ignore and not layer3d.is_disabled():
            render_layers[render_pass] = layer3d

        elif len(inclusion_layers) == 0 and not ignore and not layer3d.is_disabled():
            render_layers[render_pass] = layer3d

    return render_layers.values()



def run():
    new_aov = []
    for layer_3d in get_all_render_layers():
        ix.cmds.AddValues(["{0}.sub_pixel_filters".format(layer_3d)], ["SubPixelFilterCryptomatte"])

        cr_aov = aovFunctions.getAOVs(layer_3d)
        aovs_to_ignore = ["cryptomatte_asset","cryptomatte_asset00","cryptomatte_asset01","cryptomatte_asset02","cryptomatte_material","cryptomatte_material00","cryptomatte_material01","cryptomatte_material02","cryptomatte_object","cryptomatte_object00","cryptomatte_object01","cryptomatte_object02"]

        for aov in aovs_to_ignore:
            ignore = False
            if aov in cr_aov:
                ignore = True
            
            if not ignore:
                new_aov.append(str(aov))
            else:
                print("Cryptomatte aov already added")

        aovFunctions.addAOVs(layer_3d, new_aov)
        del new_aov[:]