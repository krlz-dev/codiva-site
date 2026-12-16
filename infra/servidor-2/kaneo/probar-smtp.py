#!/usr/bin/env python3
"""Prueba el login SMTP de contactos@codiva.cl sin imprimir la contraseña.

Puerto 587 + STARTTLS obligatorio: Hetzner bloquea la salida por 465 y 25.
"""
import smtplib, ssl
e = dict(l.strip().split("=", 1) for l in open("/root/.secrets/smtp-codiva.env") if "=" in l)
with smtplib.SMTP(e["SMTP_HOST"], int(e["SMTP_PORT"]), timeout=30) as s:
    s.starttls(context=ssl.create_default_context())
    s.login(e["SMTP_USER"], e["SMTP_PASSWORD"])
    print("login SMTP OK como", e["SMTP_USER"], "(587 + STARTTLS)")
