"""Set shading variables on vehicle geometry from layout apkg metadata."""

import ast

import ix

from asset_packages.clarisse import api as apkg_api


colours_to_int = {
    "varient_A": 0,
    "varient_B": 1,
    "varient_C": 2,
}
"""Dict to store colour-to-int mapping in order to drive switch node input."""


omit = [
    "vehicle",
    "cars",
    "suvs",
    "trucks",
    "utilityVehicles"
]
"""List to store invalid apkg group node names to avoid during traversal."""


def _store_colour_mapping(vehicle_name, vehicle_colour, colour_mapping, apkg_group):
    """Append a new entry to the colour mapping dict.

    Given a vehicle name, colour, and apkg group, add an entry to colour_mapping
    with the key being the vehicle name, and the value being another dict with
    the colour and apkg group as values of that dict.

    Args:
        vehicle_name (str): The name of the vehicle.
        vehicle_colour (str): The colour of the vehicle.
        colour_mapping (dict): A dict containing all vehicle names, their
            colours, and the name of the group node they are part of.
        apkg_group (str): The name of the vehicle's enclosing group node.

    Returns:
        colour_mapping (dict): A dict containing all vehicle names, their
            colours, and the name of the group node they are part of.
    """
    if vehicle_name not in colour_mapping.keys():
        colour_mapping[vehicle_name] = []

    temp_dict = {
        "colour": vehicle_colour,
        "group": apkg_group
    }

    colour_mapping[vehicle_name].append(temp_dict)
    return colour_mapping


def _traverse_metadata(metadata, colour_mapping, prev_dict=None, apkg_group=None):
    """Recursively search the given apkg metadata for vehicle reference nodes.

    Once a ref node is found, the name of its reference geometry, its
    assigned colour, and its enclosing group node name are retrieved
    and stored in colour_mapping as a nested dict.

    Args:
        metadata (dict): The metadata to search within.
        colour_mapping (dict): A dict to store vehicle names and their colours.
        prev_dict (dict): A dict to store the previous (parent) dict during
            metadata traversal.
        apkg_group (str): The name of the last apkg group node encountered.

    Returns:
        colour_mapping (dict): A dict containing all vehicle names, their
            colours, and the name of the group node they are part of.
    """
    for k, v in metadata.items():
        if isinstance(v, dict):
            # store latest apkg group node
            if "group" in v.keys() and k not in omit:
                apkg_group = k

            # search forwards for ref node
            if "ref" in v.keys() and isinstance(v["ref"], dict):
                if "references" in v["ref"].keys() and "overrides" not in prev_dict.keys():
                    if "shading_variant" in v["ref"]["metadata"].keys():
                        # assign vehicle colour mapping
                        vehicle_name = k
                        vehicle_colour = v["ref"]["metadata"]["shading_variant"]["color"]
                        colour_mapping = _store_colour_mapping(
                            vehicle_name,
                            vehicle_colour,
                            colour_mapping,
                            apkg_group
                        )
                        continue
                # edge case where the ref node is nested even deeper
                if "overrides" in v["ref"].keys():
                    ref_node = v["ref"]["overrides"]
                    for j in ref_node.values():
                        if "ref" in j.keys():
                            if k not in colour_mapping.keys() and "shading_variant" in j["ref"]["metadata"].keys():
                                # assign vehicle colour mapping
                                vehicle_name = k
                                vehicle_colour = j["ref"]["metadata"]["shading_variant"]["color"]
                                colour_mapping = _store_colour_mapping(
                                    vehicle_name,
                                    vehicle_colour,
                                    colour_mapping,
                                    apkg_group
                                )
            prev_dict = metadata
            _traverse_metadata(v, colour_mapping, prev_dict, apkg_group)
        else:
            try:
                # have reached leaf node, search backwards for ref node
                # parse vehicle name
                vehicle_name = prev_dict["instanceInfo"]["name"]
                vehicle_instance = prev_dict["instanceInfo"]["instance"]

                if vehicle_instance > 1:
                    vehicle_name = vehicle_name + str(vehicle_instance - 1)

                # parse vehicle colour
                vehicle_colour = prev_dict["metadata"]["color_variant"]

                # assign vehicle colour mapping
                colour_mapping = _store_colour_mapping(
                    vehicle_name,
                    vehicle_colour,
                    colour_mapping,
                    apkg_group
                )
            except (KeyError, TypeError):
                continue

    return colour_mapping


def _get_colour_from_metadata(context):
    """Retrieve a dict of all vehicle names and colours in the context.

    Given an apkg stack context, pull its metadata as a dictionary and
    traverse it to create a new dict containing name/colour pairs of all
    vehicle reference nodes found in the context.

    Args:
        context (str): The Clarisse path of an apkg stack context.

    Returns:
        dict: A dict containing all vehicle names and their colours.
    """
    stack_context = apkg_api.get_context_object(context)
    metadata = ast.literal_eval(stack_context.get_live_document().describe())["nodes"]
    return _traverse_metadata(metadata, {})


def stamp_colour_to_car(context):
    """Apply shading variables on vehicle geometries.

    The purpose of setting these shading variables is to drive the input of switch nodes
    within Clarisse's Material Editor. The values we retrieve from the metadata, together
    with the `colours_to_int` dict, inform what the shading variable values should be.

    Args:
        context (str): The Clarisse path of an apkg stack context.
    """
    # get ix.OfContext object from apkg stack context
    apkg_stack = ix.get_item(context)
    # extract colour mapping from metadata
    colour_mapping = _get_colour_from_metadata(context)
    # initialize ix.OfObjectArray to fill with all GeometryAbcMesh instances in scene
    child_objects = ix.api.OfObjectArray()
    # do that
    apkg_stack.get_all_objects("GeometryAbcMesh", child_objects)

    # loop thru each mesh (child) and assign appropriate colour
    for child in xrange(len((child_objects))):
        # get path of parent (apkg ref context)
        parent = child_objects[child].get_parent_item()
        parent_path = str(parent)
        # get path of grandparent (in case of nested ref contexts)
        grandparent = parent.get_parent_item()
        grandparent_path = str(grandparent)
        # colour to set as a shading variable
        colour_variant = None
        # initialize list to hold mesh paths that have already been assigned a colour
        colour_set = []

        # loop thru colour_mapping to find target vehicle/colour pairing
        for vehicle, details in colour_mapping.items():
            # check if this mesh's grandparent path is a ref context
            #
            # in case of nested ref contexts, eg: ../memorialDriveIntersection/suvs/chryslerVoyager/chryslerVoyager_A
            # the name of the vehicle is chryslerVoyager but the meshes live in the chryslerVoyager_A context
            #
            # so we will need to check the grandparent path, eg: ../suvs/chryslerVoyager
            # rather than the parent path, eg: ../suvs/chryslerVoyager/chryslerVoyager_A
            # to match the vehicle/colour pairing while still applying the colours to the meshes in the parent path
            #
            # we also need to check for grandparent paths first so that in the case where there are duplicate
            # ref context names, eg:
            #                       ../memorialDriveIntersection/suvs/chryslerVoyager/chryslerVoyager_A
            #                       ../memorialDriveIntersection/suvs/chryslerVoyager_A
            # colour assignments aren't mixed up.
            for detail in details:
                group = detail["group"]
                colour = detail["colour"]

                # ensure that the colour pairing is for the correct group
                if not group:
                    if parent_path.endswith(vehicle) and colour in colours_to_int.keys():
                        colour_variant = colours_to_int[colour]
                    break

                if group in grandparent_path:
                    if grandparent_path.endswith(vehicle) and colour in colours_to_int.keys():
                        # add parent path to list to prevent its meshes from having its colours overwritten by the elif below
                        colour_set.append(parent_path)
                        colour_variant = colours_to_int[colour]
                    # check if this mesh's parent path is a ref context
                    elif parent_path.endswith(vehicle) and colour in colours_to_int.keys():
                        # ensure that this colour assignment won't overwrite an existing colour assignment on this mesh
                        if parent_path not in colour_set:
                            colour_variant = colours_to_int[colour]
                    break

        # if no vehicle/colour matches were found, try again
        if colour_variant is None:
            continue

        # setup shading variable
        shading_var_attr = child_objects[child].get_attribute("shading_variables")
        shading_var_val = "color_variant = {0}".format(colour_variant)

        # apply shading variable
        if shading_var_attr is not None:
            shading_var_attr.set_string(shading_var_val)


def run():
    """Add shading variable metadata to all vehicle geometry nodes in context.

    The context in this script is "project://ASSETS/prop/APKG_prop.
    """
    stamp_colour_to_car("project://ASSETS/prop/APKG_prop")


if __name__ == "__main__":
    run()
