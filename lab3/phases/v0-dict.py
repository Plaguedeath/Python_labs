import os
import sys
import time

STAGE = os.environ.get("STAGE", "full")


def main():
    file_path = sys.argv[1]
    cities_temperature = {}
    t0 = time.perf_counter()
    with open(file_path, "rb") as file:
        if STAGE == "read":
            for line in file:
                pass
        elif STAGE == "parse":
            for line in file:
                city, temp = line.split(b";")
                temp = float(temp)
        else:
            for line in file:
                city, temp = line.split(b";")
                temp = float(temp)
                stats = cities_temperature.get(city)
                if stats is None:
                    cities_temperature[city] = [temp, temp, temp, 1]
                else:
                    if temp < stats[0]:
                        stats[0] = temp
                    stats[1] += temp
                    if temp > stats[2]:
                        stats[2] = temp
                    stats[3] += 1
    print(f"PHASE loop {time.perf_counter() - t0}", file=sys.stderr)
    if STAGE != "full":
        return
    t1 = time.perf_counter()
    cities_temperature = dict(sorted(cities_temperature.items()))
    for key in cities_temperature:
        value = round(cities_temperature[key][1] / cities_temperature[key][3], 1)
        print(f"{key.decode('utf-8')};{cities_temperature[key][0]};{value};{cities_temperature[key][2]}")
    print(f"PHASE output {time.perf_counter() - t1}", file=sys.stderr)


if __name__ == "__main__":
    main()
