# Vet Arica

Sistema web desarrollado para la clínica veterinaria Vet Arica, orientado a la digitalización y optimización de sus procesos administrativos y clínicos.

## Funcionalidades principales

- Registro y gestión de usuarios.
- Agendamiento de citas veterinarias.
- Integración de pagos mediante Webpay.
- Gestión de fichas médicas.
- Gestión y control de inventario.
- Reconocimiento de documentos mediante OCR.
- Registro y visualización de ingresos.
- Envío automatizado de correos electrónicos.

## Tecnologías utilizadas

- Python
- Django (arquitectura MVT)
- MySQL
- HTML, CSS y JavaScript
- Pipenv
- Webpay
- OCR.space
- Gmail SMTP
- PythonAnywhere

## Requisitos previos

- Python 3.12 o superior.
- Git.
- XAMPP o Laragon con el servicio de base de datos activo.

## Instalación

### 1. Clonar el repositorio

```bash
git clone <URL_DEL_REPOSITORIO>
cd <CARPETA_DEL_PROYECTO>
```

### 2. Instalar las dependencias

Instalar Pipenv y activar el entorno virtual:

```bash
pip install pipenv
pipenv install
pipenv shell
```

### 3. Configurar la base de datos

Crear una base de datos llamada `vet_arica_db` desde XAMPP o Laragon.

Configuración local:

- Usuario: root
- Contraseña: sin contraseña
- Host: localhost
- Puerto: 3306

### 4. Configurar las variables de entorno

Crear un archivo `.env` en la raíz del proyecto con las siguientes variables:

```env
SECRET_KEY=
DEBUG=True
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
OCR_SPACE_KEY=
```

| Variable | Descripción |
|---|---|
| SECRET_KEY | Clave secreta de Django. |
| DEBUG | Activa el modo de depuración local. |
| EMAIL_HOST_USER | Correo electrónico del sistema. |
| EMAIL_HOST_PASSWORD | Contraseña de aplicación de Gmail. |
| OCR_SPACE_KEY | Clave de acceso a la API de OCR.space. |

**Importante:** El archivo `.env` contiene información sensible y no debe subirse al repositorio.

### 5. Aplicar las migraciones

```bash
python manage.py migrate
```

### 6. Crear un superusuario

```bash
python manage.py createsuperuser
```

### 7. Ejecutar el servidor local

```bash
python manage.py runserver
```

Acceder al sistema desde:

http://127.0.0.1:8000/

## Despliegue en producción

El sistema se encuentra desplegado en PythonAnywhere.

Sitio web: https://vetarica.pythonanywhere.com/

## Equipo de desarrollo

- Bayron Llanten Chepillo
- Esteban Hidalgo Mamani
- Francisco Leiva Quiñinao
