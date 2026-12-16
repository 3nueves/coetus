def media(notas):
    return sum(notas) / len(notas)

def mediana(notas):
    notas.sort()
    n = len(notas)
    mid = n // 2
    if n % 2 == 0:
        return (notas[mid - 1] + notas[mid]) / 2
    else:
        return notas[mid]