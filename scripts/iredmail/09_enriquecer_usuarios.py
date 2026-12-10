#!/usr/bin/env python3
# 09_enriquecer_usuarios.py

import csv

from common.migration_utils import check_step, mark_step
check_step("07_transformar_usuarios")

# Configuración de rutas de archivos
archivo_csv = './work/usuarios.csv'
archivo_ldif_salida = './work/enriquecer_usuarios.ldif'

# Configuración del entorno LDAP e iRedMail
BASE_DN = "o=domains,dc=example,dc=org"
# DOMINIO_POC = "iredmail.example.org"

print(f"[*] Procesando {archivo_csv} para generar modificaciones LDAP...")

with open(archivo_csv, mode='r', encoding='utf-8') as f_in, \
     open(archivo_ldif_salida, mode='w', encoding='utf-8') as f_out:
    
    lector = csv.DictReader(f_in)
    contador = 0
    
    for fila in lector:
        uid = fila['uid'].strip()
        mail = fila['mail'].strip()
        given_name = fila['givenName'].strip()
        sn = fila['sn'].strip()
        employee_number = fila['employeeNumber'].strip()
        description = fila['description'].strip()
        
        if not uid or not mail:
            continue
            
        dominio_user = mail.split('@')[1] if '@' in mail else 'example.org'
        
        # DN según el esquema de iRedMail
        dn = f"mail={mail},ou=Users,domainName={dominio_user},{BASE_DN}"
        
        # shadowAddress (no utilizado en la PoC final)
        # shadow_address = f"{uid}@{DOMINIO_POC}"
        
        f_out.write(f"dn: {dn}\n")
        f_out.write("changetype: modify\n")
        
        if given_name:
            f_out.write("replace: givenName\n")
            f_out.write(f"givenName: {given_name}\n")
            f_out.write("-\n")
            
        if sn:
            f_out.write("replace: sn\n")
            f_out.write(f"sn: {sn}\n")
            f_out.write("-\n")
            
        if employee_number:
            f_out.write("replace: employeeNumber\n")
            f_out.write(f"employeeNumber: {employee_number}\n")
            f_out.write("-\n")
            
        if description:
            f_out.write("replace: description\n")
            f_out.write(f"description: {description}\n")
            f_out.write("-\n")
            
        # f_out.write("replace: shadowAddress\n")
        # f_out.write(f"shadowAddress: {shadow_address}\n")
        # f_out.write("-\n")
        
        # Fin de la entrada LDIF
        f_out.write("\n")
        contador += 1

print(f"[+] Archivo LDIF generado exitosamente en: {archivo_ldif_salida}")
print(f"[+] Se prepararon modificaciones para {contador} usuarios.")
