import sys
from stats import StationStats


def main() -> None:
    file_path = sys.argv[1]
    cities_temperature: dict[bytes, StationStats] = {}
    get = cities_temperature.get  # v2: поиск метода один раз, а не на каждой строке

    with open(file_path, "rb") as file:
        for line in file:
            
            city, temp = line.split(b";")
            value = float(temp)
            stats = get(city)
            if stats is None:
                cities_temperature[city] = StationStats(value)
            else:
                stats.update(value)

    for key in sorted(cities_temperature):
        print(f"{key.decode('utf-8')};{cities_temperature[key]}")


if __name__ == "__main__":
    main()
