import json
from commandcenter import UNIT_TYPEID

class TechTreeData:
    def __init__(self, path="techtree.json"):
        with open(path, "r") as f: #Read from techtree.json
            self.data = json.load(f)
        self.requirements = self._build_requirements()

    def _build_requirements(self):
        req = {} #Dictionary of requirements, acting like a tech tree
        #We only load the terran units
        terran = self.data["terran"]

        for producer_id_str, producer_data in terran.items():
            producer_id = int(producer_id_str)
            # --- BUILD ENTRIES ---
            if "builds" in producer_data:
                for build in producer_data["builds"]:
                    unit_id = build["unit"]

                    #Go through the JSON "requires" list
                    if "requires" in build:
                        for requirement in build["requires"]:
                            if requirement["type"] == "unitCount":
                                # always ensure it's a set
                                units = requirement["unit"]
                                if isinstance(units, list):
                                    req.setdefault(unit_id, set()).update(units)
                                else:
                                    req.setdefault(unit_id, set()).add(units)
                    else:
                        # Otherwise default to producer
                        req.setdefault(unit_id, set()).add(producer_id)

            # --- MORPH ENTRIES ---
            if "morphs" in producer_data:
                for morph in producer_data["morphs"]:
                    unit_id = morph["unit"]

                    #Morph ALWAYS requires the producer (base building)
                    req.setdefault(unit_id, set()).add(producer_id)

                    #Extra requirements?
                    if "requires" in morph:
                        for requirement in morph["requires"]:
                            if requirement["type"] == "unitCount":
                                req[unit_id].update(requirement["unit"])

        return req

    def get_required_buildings(self, unit_id: int):
        """Return set of unitTypeID required to produce unit"""
        return self.requirements.get(unit_id, set())
