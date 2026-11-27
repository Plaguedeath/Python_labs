import sys


def main():
    
    file_path = sys.argv[1]
    cities_temperature = {}

    with open(file_path, 'rb') as file:  
        for line in file:  
           
            city, temp = line.split(b';')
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
        
        
        cities_temperature = dict(sorted(cities_temperature.items()))
        for key in cities_temperature:
                value = round(cities_temperature[key][1]/cities_temperature[key][3],1) #value  ты кто
                print(f"{key.decode('utf-8')};{cities_temperature[key][0]};{value};{cities_temperature[key][2]}")

if __name__ == "__main__":
    main()


#1. За счёт чего байт быстрее
#2. Что получаем из .get
#3. items
#4. Iterable
#5. init
#6. uv.lock and pyproject
#7. Python version 3.13 