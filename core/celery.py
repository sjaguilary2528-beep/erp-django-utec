# core/celery.py
import os
from celery import Celery

# Establece el módulo de configuración de Django por defecto
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

# Crea la instancia de Celery
app = Celery('core')

# Carga la configuración desde settings.py (usando el prefijo CELERY_)
app.config_from_object('django.conf:settings', namespace='CELERY')

# Busca tareas automáticamente en las apps de Django
app.autodiscover_tasks()

@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Tarea de diagnóstico — muestra el request de la tarea.

    Ejecutar para verificar que el worker está funcionando:
        from core.celery import debug_task
        debug_task.delay()
    """
    print(f'Request: {self.request!r}')