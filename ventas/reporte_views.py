import logging
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.mail import EmailMultiAlternatives
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.html import escape
from django.views.decorators.http import require_POST

from ventas.models import Pedido

logger = logging.getLogger(__name__)


def _ultima_compra():
    """Última compra pagada (la más reciente por fecha de pago)."""
    return (
        Pedido.objects
        .filter(estado='pagado', fecha_pago__isnull=False)
        .order_by('-fecha_pago')
        .first()
    )


def _renglones(pedido):
    renglones = []
    for item in pedido.items_snapshot or []:
        precio = Decimal(str(item.get('precio', '0')))
        cantidad = int(item.get('cantidad', 0))
        renglones.append({
            'nombre': item.get('nombre', 'Sin nombre'),
            'cantidad': cantidad,
            'precio': precio,
            'subtotal': precio * cantidad,
        })
    return renglones


@staff_member_required
def reporte_ventas_hoy(request):
    """Muestra solo la última compra pagada."""
    pedido = _ultima_compra()
    return render(request, 'ventas/reporte_hoy.html', {
        'pedido': pedido,
        'renglones': _renglones(pedido) if pedido else [],
    })


@staff_member_required
@require_POST
def enviar_reporte_correo(request):
    """Envía por correo el reporte de la última compra pagada."""
    pedido = _ultima_compra()
    if pedido is None:
        messages.error(request, 'No hay compras pagadas para reportar.')
        return redirect('reporte_ventas_hoy')

    destinatario = settings.ADMINS[0][1] if settings.ADMINS else request.user.email
    if not destinatario:
        messages.error(request, 'No hay correo de destino configurado (ADMINS).')
        return redirect('reporte_ventas_hoy')

    renglones = _renglones(pedido)
    fecha = timezone.localtime(pedido.fecha_pago).strftime('%d/%m/%Y %H:%M')
    cliente = str(pedido.cliente) if pedido.cliente else '—'

    filas_txt = '\n'.join(
        f"- {r['nombre']} x{r['cantidad']}  ${r['precio']}  =  ${r['subtotal']}"
        for r in renglones
    )
    texto = (
        f"Reporte de venta {pedido.numero_pedido}\n"
        f"Cliente: {cliente}\n"
        f"Fecha de pago: {fecha}\n\n"
        f"{filas_txt}\n\n"
        f"Total pagado: ${pedido.total_pagado}\n"
    )

    filas_html = ''.join(
        f"<tr><td style='padding:6px;border-bottom:1px solid #ddd'>{escape(r['nombre'])}</td>"
        f"<td style='padding:6px;border-bottom:1px solid #ddd;text-align:right'>{r['cantidad']}</td>"
        f"<td style='padding:6px;border-bottom:1px solid #ddd;text-align:right'>${r['precio']}</td>"
        f"<td style='padding:6px;border-bottom:1px solid #ddd;text-align:right'>${r['subtotal']}</td></tr>"
        for r in renglones
    )
    html = (
        f"<div style='font-family:Arial,sans-serif;max-width:600px'>"
        f"<h2>📊 Reporte de venta {escape(pedido.numero_pedido)}</h2>"
        f"<p><b>Cliente:</b> {escape(cliente)}<br><b>Fecha de pago:</b> {fecha}</p>"
        f"<table style='width:100%;border-collapse:collapse'>"
        f"<tr><th style='text-align:left'>Producto</th><th style='text-align:right'>Cant.</th>"
        f"<th style='text-align:right'>Precio</th><th style='text-align:right'>Subtotal</th></tr>"
        f"{filas_html}</table>"
        f"<h3 style='text-align:right'>Total pagado: ${pedido.total_pagado}</h3></div>"
    )

    try:
        msg = EmailMultiAlternatives(
            subject=f'Reporte de venta {pedido.numero_pedido} — ${pedido.total_pagado}',
            body=texto,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[destinatario],
        )
        msg.attach_alternative(html, 'text/html')
        msg.send()
    except Exception:
        logger.exception('No se pudo enviar el reporte de %s', pedido.numero_pedido)
        messages.error(
            request, 'No se pudo enviar el correo. Revisa la configuración de SendGrid.'
        )
    else:
        messages.success(
            request, f'Reporte de {pedido.numero_pedido} enviado a {destinatario}.'
        )
    return redirect('reporte_ventas_hoy')