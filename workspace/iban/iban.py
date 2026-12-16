def validar_iban(iban):
    if len(iban) != 24:
        return False
    if not iban.startswith('ES'):
        return False
    # Convertir IBAN a formato para cálculo
    iban_reformado = iban[4:] + '142800'  # '142800' es el código del país
    iban_reformado = ''.join(str(int(char)) if char.isdigit() else str(ord(char) - 55) for char in iban_reformado)
    # Calcular el módulo 97
    return int(iban_reformado) % 97 == 1