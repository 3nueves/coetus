def validar_iban(iban):
    if len(iban) != 24 or not iban.startswith('ES'):
        return False
    # Mover los 4 primeros caracteres al final
    iban_reformado = iban[4:] + iban[:4]
    # Convertir letras a números
    iban_numerico = ''.join(str(int(char, 36)) if char.isalpha() else char for char in iban_reformado)
    # Validar el IBAN usando el módulo 97
    return int(iban_numerico) % 97 == 1