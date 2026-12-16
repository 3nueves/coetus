def media(notas):
    return sum(notas) / len(notas)

def mediana(notas):
    notas.sort()
    n = len(notas)
    if n % 2 == 0:
        return (notas[n // 2 - 1] + notas[n // 2]) / 2
    else:
        return notas[n // 2]