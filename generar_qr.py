#!/usr/bin/env python3
"""generar_qr.py — QR + PDF de la tarjeta (fase 3: delivery imprimible).

Genera:  qr.png (alta resolución), qr.svg (vectorial), tarjeta.pdf (A6 con marca + QR)
"""
import json, os, sys
import segno
from reportlab.lib.pagesizes import A6
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader


def generar(carpeta, url=None):
    n = json.load(open(os.path.join(carpeta, 'negocio.json'), encoding='utf-8'))
    p = n['paleta']
    url = url or n.get('url_publica') or ('https://wisdommdk.github.io/visage/' + n['slug'] + '/')
    qr = segno.make(url, error='h')
    qr.save(os.path.join(carpeta, 'qr.svg'), scale=10, dark=p['verde_900'], light='#ffffff', border=4)
    qr.save(os.path.join(carpeta, 'qr.png'), scale=14, dark=p['verde_900'], light='#ffffff', border=4)

    W, H = A6
    c = canvas.Canvas(os.path.join(carpeta, 'tarjeta.pdf'), pagesize=A6)
    c.setFillColor(p['crema']); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(p['verde_900']); c.rect(0, H - 46 * mm, W, 46 * mm, fill=1, stroke=0)

    c.setFillColor('#ffffff'); c.setFont('Times-Bold', 26)
    c.drawCentredString(W / 2, H - 24 * mm, n['marca'])
    c.setFont('Helvetica', 10.5); c.setFillColor('#d9ecdf')
    c.drawCentredString(W / 2, H - 31 * mm, n['tagline'])
    c.setFont('Helvetica-Oblique', 9); c.drawCentredString(W / 2, H - 38 * mm, n['colonia'] + ' · CDMX')

    lado = 46 * mm
    c.drawImage(ImageReader(os.path.join(carpeta, 'qr.png')), (W - lado) / 2, 40 * mm, lado, lado,
                preserveAspectRatio=True, mask='auto')
    c.setFillColor(p['tinta']); c.setFont('Helvetica-Bold', 11)
    c.drawCentredString(W / 2, 32 * mm, 'Escanea para ver servicios y agendar')
    c.setFont('Helvetica', 9); c.setFillColor('#50443d')
    c.drawCentredString(W / 2, 26 * mm, 'WhatsApp ' + n['telefono'])
    c.drawCentredString(W / 2, 21 * mm, n['direccion'])
    c.drawCentredString(W / 2, 17 * mm, n['colonia'] + ', CP ' + n['cp'])
    c.setFont('Helvetica', 7.5); c.setFillColor('#50443d')
    c.drawCentredString(W / 2, 9 * mm, url)
    c.showPage(); c.save()
    print('OK  qr.png  qr.svg  tarjeta.pdf  ->  ' + url)


if __name__ == '__main__':
    generar(sys.argv[1] if len(sys.argv) > 1 else '.', sys.argv[2] if len(sys.argv) > 2 else None)
