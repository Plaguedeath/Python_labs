import sys
from stats import StationStats


def main() -> None:
    file_path = sys.argv[1]
    
    cities_temperature: dict[bytes, StationStats] = {}

    with open(file_path, "rb") as file:

        for line in file:

            city, temp = line.split(b";")
            value = float(temp)

            stats = cities_temperature.get(city)
            if stats is None:
                cities_temperature[city] = StationStats(value)

            else:
                stats.update(value)

    for key in sorted(cities_temperature):
        stats = cities_temperature[key]
        print(f"{key.decode('utf-8')};{stats}")


if __name__ == "__main__":
    main()



#1. За счёт чего байт быстрее
#2. Что получаем из .get
#3. items
#4. Iterable
#5. init
#6. uv.lock and pyproject    
