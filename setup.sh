#!/bin/bash

echo "======================================"
echo "  LMS - Setup y Verificación Rápida"
echo "======================================"
echo ""

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

export GOOGLE_OAUTH_CLIENT_ID="tu_client_id_aqui"
export GOOGLE_OAUTH_CLIENT_SECRET="tu_client_secret_aqui"

# Check if we're in the right directory
if [ ! -f "manage.py" ]; then
    echo -e "${RED}❌ Error: No se encuentra manage.py${NC}"
    echo "Por favor ejecuta este script desde el directorio raíz del proyecto LMS"
    exit 1
fi

echo -e "${YELLOW}📋 Paso 1: Verificando dependencias...${NC}"
pip list | grep -E "django-allauth|djangorestframework" > /dev/null
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Dependencias instaladas${NC}"
else
    echo -e "${RED}❌ Faltan dependencias. Ejecuta: pip install -r requirements.txt${NC}"
    exit 1
fi

echo ""
echo -e "${YELLOW}📋 Paso 2: Ejecutando migraciones...${NC}"
python manage.py migrate
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓ Migraciones aplicadas${NC}"
else
    echo -e "${RED}❌ Error al aplicar migraciones${NC}"
    exit 1
fi

echo ""
echo -e "${YELLOW}📋 Paso 3: Verificando configuración de Site...${NC}"
python manage.py shell << EOF
from django.contrib.sites.models import Site
site = Site.objects.get_current()
if site.domain == 'example.com':
    site.domain = 'localhost:8000'
    site.name = 'LMS'
    site.save()
    print('✓ Site configurado correctamente')
else:
    print(f'✓ Site ya configurado: {site.domain}')
EOF

echo ""
echo -e "${YELLOW}📋 Paso 4: Verificando superusuario...${NC}"
python manage.py shell << EOF
from django.contrib.auth.models import User
if User.objects.filter(is_superuser=True).exists():
    print('✓ Superusuario ya existe')
else:
    print('❌ No hay superusuario. Créalo con: python manage.py createsuperuser')
EOF

echo ""
echo -e "${GREEN}======================================"
echo "  ✅ Setup Completo"
echo "======================================${NC}"
echo ""
echo "📝 Próximos pasos:"
echo ""
echo "1. Si no tienes superusuario, créalo:"
echo -e "   ${YELLOW}python manage.py createsuperuser${NC}"
echo ""
echo "2. Inicia el servidor:"
echo -e "   ${YELLOW}python manage.py runserver${NC}"
echo ""
echo "3. Configura Google OAuth (opcional):"
echo -e "   - Ve a: ${YELLOW}http://localhost:8000/admin/${NC}"
echo -e "   - Social applications → Add"
echo -e "   - Sigue las instrucciones en ${YELLOW}SETUP_OAUTH_EMAIL.md${NC}"
echo ""
echo "4. Prueba las funcionalidades:"
echo -e "   - Registro: ${YELLOW}http://localhost:8000/api/lms/registro/${NC}"
echo -e "   - Login: ${YELLOW}http://localhost:8000/api/lms/login/${NC}"
echo -e "   - Cursos: ${YELLOW}http://localhost:8000/${NC}"
echo -e "   - Mis Cursos: ${YELLOW}http://localhost:8000/api/lms/my-courses/${NC}"
echo ""
echo "📖 Para más información, consulta:"
echo "   - IMPLEMENTACION_COMPLETA.md"
echo "   - SETUP_OAUTH_EMAIL.md"
echo ""
