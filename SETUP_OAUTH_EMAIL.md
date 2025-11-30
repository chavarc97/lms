# Configuración de Google OAuth2 y Email

## Configuración de Google OAuth2

### 1. Crear credenciales de Google

1. Ve a [Google Cloud Console](https://console.cloud.google.com/)
2. Crea un nuevo proyecto o selecciona uno existente
3. Habilita la API de Google+ 
4. Ve a "Credenciales" → "Crear credenciales" → "ID de cliente de OAuth 2.0"
5. Configura la pantalla de consentimiento OAuth
6. Para "Orígenes de JavaScript autorizados", agrega:
   - `http://localhost:8000`
   - `http://127.0.0.1:8000`
7. Para "URIs de redireccionamiento autorizados", agrega:
   - `http://localhost:8000/accounts/google/login/callback/`
   - `http://127.0.0.1:8000/accounts/google/login/callback/`

### 2. Configurar variables de entorno

Crea un archivo `.env` en la raíz del proyecto:

```bash
GOOGLE_OAUTH_CLIENT_ID=tu_client_id_aqui
GOOGLE_OAUTH_CLIENT_SECRET=tu_client_secret_aqui
```

O exporta las variables en tu shell:

```bash
export GOOGLE_OAUTH_CLIENT_ID="tu_client_id_aqui"
export GOOGLE_OAUTH_CLIENT_SECRET="tu_client_secret_aqui"
```

### 3. Configurar Social App en Django Admin

1. Ejecuta las migraciones:
```bash
python manage.py migrate
```

2. Accede al admin de Django: http://localhost:8000/admin/

3. Ve a "Sites" y verifica que existe un site con domain="localhost:8000" o "127.0.0.1:8000"

4. Ve a "Social applications" y crea una nueva:
   - Provider: Google
   - Name: Google OAuth
   - Client id: (tu client id de Google)
   - Secret key: (tu secret key de Google)
   - Sites: Selecciona tu site (localhost:8000)

## Configuración de Email

### Desarrollo (Console Backend - Ya configurado)

Por defecto, el proyecto usa `console` backend que imprime los emails en la consola:

```python
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
```

Los emails aparecerán en la terminal donde ejecutas el servidor.

### Producción (SMTP)

Para usar un servidor SMTP real (Gmail, SendGrid, etc.), actualiza `settings.py`:

```python
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'tu_email@gmail.com'
EMAIL_HOST_PASSWORD = 'tu_app_password'  # Usar App Password de Gmail
DEFAULT_FROM_EMAIL = 'noreply@tusitio.com'
```

#### Para Gmail:
1. Activa la verificación en 2 pasos
2. Genera una "Contraseña de aplicación" en tu cuenta de Google
3. Usa esa contraseña en `EMAIL_HOST_PASSWORD`

## Flujo de Autenticación

### Registro con Email

1. Usuario se registra en `/api/lms/registro/`
2. La cuenta se crea pero está inactiva (`is_active=False`)
3. Se envía un email con enlace de activación
4. Usuario hace clic en el enlace
5. La cuenta se activa y el usuario puede iniciar sesión

### Login con Google OAuth2

1. Usuario hace clic en "Iniciar sesión con Google"
2. Es redirigido a Google para autenticación
3. Después de aprobar, Google redirige de vuelta
4. Si es un nuevo usuario, se crea una cuenta automáticamente
5. Si ya existe, se vincula a la cuenta existente
6. Usuario es redirigido a `/perfil/`

## URLs Disponibles

- `/api/lms/registro/` - Registro de usuario
- `/api/lms/login/` - Inicio de sesión
- `/api/lms/logout/` - Cerrar sesión
- `/api/lms/activate/<uidb64>/<token>/` - Activación de cuenta por email
- `/accounts/google/login/` - Inicio de sesión con Google
- `/api/lms/my-courses/` - Mis cursos inscritos
- `/api/lms/course/<slug>/` - Detalle de curso
- `/api/lms/perfil/` - Perfil de usuario

## Verificación del Setup

1. Inicia el servidor:
```bash
python manage.py runserver
```

2. Verifica que puedes:
   - Registrarte con email (verás el email en la consola)
   - Activar la cuenta con el link del email
   - Iniciar sesión normalmente
   - Ver el botón de "Iniciar sesión con Google"
   - Inscribirte en cursos
   - Ver tus cursos en "Mis Cursos"
   - Ver detalles completos de cada curso

## Solución de Problemas

### Error: "SocialApp matching query does not exist"

Necesitas crear la Social App en el admin de Django (ver paso 3.4 arriba).

### El botón de Google no aparece

Verifica que:
1. `django-allauth` esté instalado
2. Las credenciales de Google estén configuradas
3. Exista un SocialApp para Google en el admin

### Los emails no se envían

En desarrollo, los emails se imprimen en la consola donde corre el servidor.
Verifica que `EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'` esté en settings.py.

### Error de redirección de Google

Verifica que las URIs de redirección en Google Cloud Console coincidan exactamente con:
`http://localhost:8000/accounts/google/login/callback/`
