"""The processor and memory readings of the three computers the fitness check grades (PLANT_LOADS, ICD v1.43).

fmStatus.py compared constants. Here they are the world's: a slow walk each, kept between the normal bounds, from
their own generator so a seeded flight's other readings do not move. A hold (`processor_load`, `memory_load`) sets
every component's reading, to fly a fault.
"""

from fmofp_bus.icd import messages as m

COMPONENTS = ("flight_control", "navigation", "avionics")
PROCESSOR = (35.0, 70.0)   # under the 80 % warning
MEMORY = (40.0, 68.0)      # under the 75 % warning


class LoadWorld:
    def __init__(self, rng):
        self.rng = rng
        self.epoch = 0
        self.processor = [50.0] * len(COMPONENTS)
        self.memory = [55.0] * len(COMPONENTS)

    def step(self):
        for values, (low, high) in ((self.processor, PROCESSOR), (self.memory, MEMORY)):
            for i, value in enumerate(values):
                values[i] = min(high, max(low, value + self.rng.uniform(-2.0, 2.0)))
        self.epoch = self.epoch % 255 + 1

    def message(self, hold=None):
        if self.epoch == 0:
            return m.PlantLoads()
        hold = hold or {}
        fields = {"epoch": self.epoch}
        for i, name in enumerate(COMPONENTS):
            fields[f"{name}_processor"] = int(round(hold.get("processor_load", self.processor[i])))
            fields[f"{name}_memory"] = int(round(hold.get("memory_load", self.memory[i])))
        return m.PlantLoads(**fields)
