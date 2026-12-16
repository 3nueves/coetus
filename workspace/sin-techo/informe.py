def aprobados(notas, minimo=5):
    return sum(1 for nota in notas if nota >= minimo)