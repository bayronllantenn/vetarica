<p align="center">
  <img src="inicio/static/inicio/img/marca/logo.jpg" alt="Vet Arica" width="140">
</p>

<h1 align="center">Vet Arica</h1>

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
- SQLite (etapa de desarrollo y pruebas)
- MySQL / MariaDB (producción definitiva)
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

Se solicitarán el correo, el RUT, el teléfono y la contraseña.

### 7. Ejecutar el servidor local

```bash
python manage.py runserver
```

Acceder al sistema desde:

http://127.0.0.1:8000/

## Despliegue

El sistema se encuentra desplegado en PythonAnywhere.

Sitio web: https://vetarica.pythonanywhere.com/

Actualmente, por estar en etapa de desarrollo y pruebas, el sitio utiliza SQLite (`USAR_SQLITE=True` en el `.env`) y el modo de depuración está desactivado. Para la puesta en producción definitiva se utilizará MySQL; gracias al ORM de Django no es necesario modificar el código, solo la configuración de la base de datos.

## Equipo de desarrollo

- Bayron Llanten Chepillo
- Esteban Hidalgo Mamani
- Francisco Leiva Quiñinao
