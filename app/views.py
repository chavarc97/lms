from rest_framework import viewsets, status, filters, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.filters import SearchFilter, OrderingFilter
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.http import JsonResponse
from django_filters.rest_framework import DjangoFilterBackend
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .forms import RegistroForm

from .models import (
    Profile, Course_Category, DifficultyLevel, CourseStatus,
    Course, LessonType, Lesson, EnrollmentStatus, Enrollment,
    LessonProgress, Comment
)
from .serializers import (
    ProfileSerializer, UserSerializer, UserCreateSerializer, UserListSerializer,
    CourseCategorySerializer, DifficultyLevelSerializer, CourseStatusSerializer,
    LessonTypeSerializer, EnrollmentStatusSerializer,
    CourseSerializer, CourseListSerializer, CourseCreateUpdateSerializer,
    LessonSerializer, LessonListSerializer, LessonProgressSerializer,
    EnrollmentSerializer, EnrollmentCreateSerializer, EnrollmentListSerializer,
    CommentSerializer, CommentListSerializer
)

# =================== HOME ===================
def index(request):
        # Fetch all published courses
    courses = Course.objects.filter(
        published_at__isnull=False
    ).select_related(
        'instructor', 'category', 'difficulty_level', 'status'
    ).order_by('-created_at')
    
    context = {
        'courses': courses,
    }
    return render(request, 'index.html', context)

# AUTH Views
def registro(request):
    if request.method == 'POST':
        form = RegistroForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.is_active = False  # User inactive until email is verified
            user.save()
            
            # Create profile for the user
            Profile.objects.get_or_create(user=user)
            
            # Send activation email
            from django.utils.http import urlsafe_base64_encode
            from django.utils.encoding import force_bytes
            from django.contrib.auth.tokens import default_token_generator
            from django.template.loader import render_to_string
            from django.core.mail import EmailMultiAlternatives
            from django.urls import reverse
            
            mail_subject = 'Activa tu cuenta en LMS'
            
            # Generate token and uid
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            
            # Build absolute URL for activation
            activation_path = reverse('activate', kwargs={'uidb64': uid, 'token': token})
            activation_url = request.build_absolute_uri(activation_path)
            
            # Render HTML email
            html_message = render_to_string('registration/activation_email.html', {
                'user': user,
                'activation_url': activation_url,
            })
            
            # Create plain text version
            text_message = f"""
Hola {user.username},

Gracias por registrarte en LMS.

Para activar tu cuenta, por favor visita el siguiente enlace:
{activation_url}

Si no creaste esta cuenta, puedes ignorar este mensaje.

Saludos,
El equipo de LMS
            """
            
            # Send email with both HTML and text versions
            email = EmailMultiAlternatives(
                mail_subject,
                text_message,
                to=[user.email]
            )
            email.attach_alternative(html_message, "text/html")
            email.send()
            
            # Redirect to verification sent page with email context
            request.session['verification_email'] = user.email
            return redirect('verification_sent')
    else:
        form = RegistroForm()
    return render(request, 'users/registro.html', {'form': form})


def iniciar_sesion(request):
    # Detect whether a Google SocialApp is configured for allauth so the
    # template can safely show/hide the provider login link.
    google_provider_enabled = False
    try:
        from allauth.socialaccount.models import SocialApp
        google_provider_enabled = SocialApp.objects.filter(
            provider='google').exists()
    except Exception:
        # allauth may not be available or DB may not have SocialApp entries.
        google_provider_enabled = False

    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('perfil')
        else:
            messages.error(request, 'Credenciales incorrectas')
            # Redirect to home so the base template (which contains the login modal)
            # will render the messages and our JS will keep the modal open.
            return redirect('home')
    return render(request, 'users/login.html', {'google_provider_enabled': google_provider_enabled})

def cerrar_sesion(request):
    logout(request)
    messages.success(request, 'Sesión cerrada exitosamente')
    return redirect('home')

def activate_account(request, uidb64, token):
    """Activate user account with email verification token"""
    from django.utils.http import urlsafe_base64_decode
    from django.utils.encoding import force_str
    from django.contrib.auth.tokens import default_token_generator
    
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None
    
    if user is not None and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save()
        messages.success(request, '¡Tu cuenta ha sido activada exitosamente! Ahora puedes iniciar sesión.')
        return redirect('home')
    else:
        messages.error(request, 'El enlace de activación es inválido o ha expirado.')
        return redirect('home')

def verification_sent(request):
    """Display verification email sent page"""
    email = request.session.get('verification_email', '')
    return render(request, 'users/verification_sent.html', {'email': email})

@login_required
def perfil(request):
    return render(request, 'users/perfil.html')

def course_detail(request, slug):
    """Display detailed information about a course"""
    course = get_object_or_404(
        Course.objects.select_related('instructor', 'category', 'difficulty_level', 'status')
        .prefetch_related('lessons'),
        slug=slug
    )
    
    # Check if user is enrolled
    is_enrolled = False
    enrollment = None
    if request.user.is_authenticated:
        enrollment = Enrollment.objects.filter(user=request.user, course=course).first()
        is_enrolled = enrollment is not None
    
    # Get course lessons
    lessons = course.lessons.filter(is_published=True).order_by('order_index')
    total_duration = sum(lesson.duration_minutes for lesson in lessons)
    
    # Get course reviews
    reviews = Comment.objects.filter(course=course, is_review=True).select_related('user')
    
    context = {
        'course': course,
        'is_enrolled': is_enrolled,
        'enrollment': enrollment,
        'lessons': lessons,
        'lessons_count': lessons.count(),
        'total_duration': total_duration,
        'reviews': reviews,
    }
    return render(request, 'courses/course_detail.html', context)

@login_required
def my_courses(request):
    """Display list of courses the user is enrolled in"""
    enrollments = Enrollment.objects.filter(
        user=request.user
    ).select_related(
        'course', 'course__instructor', 'course__category', 'status'
    ).prefetch_related(
        'course__lessons'
    ).order_by('-enrolled_at')
    
    context = {
        'enrollments': enrollments,
    }
    return render(request, 'courses/my_courses.html', context)

@login_required
def enroll_course(request, course_id):
    """Enroll user in a course"""
    course = get_object_or_404(Course, id=course_id)
    
    if request.method == 'POST':
        # Check if already enrolled
        existing_enrollment = Enrollment.objects.filter(
            user=request.user,
            course=course
        ).first()
        
        if existing_enrollment:
            messages.info(request, f'Ya estás inscrito en "{course.title}"')
        else:
            # Get or create "active" enrollment status
            active_status, _ = EnrollmentStatus.objects.get_or_create(
                status_name='active',
                defaults={'description': 'Active enrollment'}
            )
            
            # Create enrollment
            enrollment = Enrollment.objects.create(
                user=request.user,
                course=course,
                status=active_status,
                progress_percentage=0
            )
            
            # Create progress records for all lessons
            lessons = course.lessons.all()  # type: ignore
            for lesson in lessons:
                LessonProgress.objects.create(
                    enrollment=enrollment,
                    lesson=lesson,
                    is_completed=False
                )
            
            messages.success(request, f'¡Te has inscrito exitosamente en "{course.title}"!')
    
    return redirect('course_detail', slug=course.slug)

def list_courses(request):
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' and request.method == 'GET':
        courses = list(Course.objects.all().values(
            'id', 'title', 'description'))
        return JsonResponse({'courses': courses})
    return JsonResponse({'error': 'bad request'}, status=400)


#==========================================================
# REST Views
# ==================== USER & PROFILE ====================

class UserViewSet(viewsets.ModelViewSet):
    """
    ViewSet para gestionar usuarios.
    
    list: Listar todos los usuarios
    create: Crear un nuevo usuario
    retrieve: Obtener detalles de un usuario
    update: Actualizar un usuario
    destroy: Eliminar un usuario
    """
    queryset = User.objects.select_related('profile').all()
    serializer_class = UserSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['username', 'email', 'first_name', 'last_name']
    ordering_fields = ['date_joined', 'username']
    
    def get_serializer_class(self):  # pyright: ignore[reportIncompatibleMethodOverride]
        if self.action == 'create':
            return UserCreateSerializer
        elif self.action == 'list':
            return UserListSerializer
        return UserSerializer
    
    @swagger_auto_schema(
        operation_description="Obtener el perfil del usuario",
        responses={200: ProfileSerializer()}
    )
    @action(detail=True, methods=['get'])
    def profile(self, request, pk=None):
        """Obtener el perfil del usuario"""
        user = self.get_object()
        serializer = ProfileSerializer(user.profile)
        return Response(serializer.data)
    
    @swagger_auto_schema(
        operation_description="Actualizar el perfil del usuario",
        request_body=ProfileSerializer,
        responses={200: ProfileSerializer()}
    )
    @action(detail=True, methods=['patch'])
    def update_profile(self, request, pk=None):
        """Actualizar el perfil del usuario"""
        user = self.get_object()
        serializer = ProfileSerializer(user.profile, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @swagger_auto_schema(
        operation_description="Obtener los cursos donde el usuario es instructor",
        responses={200: CourseListSerializer(many=True)}
    )
    @action(detail=True, methods=['get'])
    def courses_taught(self, request, pk=None):
        """Obtener los cursos que enseña el usuario"""
        user = self.get_object()
        courses = user.courses.all()
        serializer = CourseListSerializer(courses, many=True)
        return Response(serializer.data)
    
    @swagger_auto_schema(
        operation_description="Obtener las inscripciones del usuario",
        responses={200: EnrollmentListSerializer(many=True)}
    )
    @action(detail=True, methods=['get'])
    def enrollments(self, request, pk=None):
        """Obtener las inscripciones del usuario"""
        user = self.get_object()
        enrollments = user.enrollments.select_related('course', 'status').all()
        serializer = EnrollmentListSerializer(enrollments, many=True)
        return Response(serializer.data)


class ProfileViewSet(viewsets.ModelViewSet):
    """
    ViewSet para gestionar perfiles de usuario.
    """
    queryset = Profile.objects.select_related('user').all()
    serializer_class = ProfileSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['is_instructor']
    search_fields = ['user__username', 'bio']



# ==================== LOOKUPS (Categorías, Niveles, Estados, etc.) ====================

class CourseCategoryViewSet(viewsets.ModelViewSet):
    """
    ViewSet para gestionar categorías de cursos.
    """
    queryset = Course_Category.objects.all()
    serializer_class = CourseCategorySerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['is_active']
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'created_at']
    lookup_field = 'slug'
    
    @swagger_auto_schema(
        operation_description="Obtener cursos de una categoría",
        responses={200: CourseListSerializer(many=True)}
    )
    @action(detail=True, methods=['get'])
    def courses(self, request, slug=None):
        """Obtener cursos de una categoría específica"""
        category = self.get_object()
        courses = category.course_set.all()
        serializer = CourseListSerializer(courses, many=True)
        return Response(serializer.data)


class DifficultyLevelViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet de solo lectura para niveles de dificultad.
    """
    queryset = DifficultyLevel.objects.all()
    serializer_class = DifficultyLevelSerializer


class CourseStatusViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet de solo lectura para estados de curso.
    """
    queryset = CourseStatus.objects.all()
    serializer_class = CourseStatusSerializer


class LessonTypeViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet de solo lectura para tipos de lección.
    """
    queryset = LessonType.objects.all()
    serializer_class = LessonTypeSerializer


class EnrollmentStatusViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet de solo lectura para estados de inscripción.
    """
    queryset = EnrollmentStatus.objects.all()
    serializer_class = EnrollmentStatusSerializer


# ==================== COURSES ====================

class CourseViewSet(viewsets.ModelViewSet):
    """
    ViewSet para gestionar cursos.
    
    list: Listar todos los cursos
    create: Crear un nuevo curso
    retrieve: Obtener detalles de un curso
    update: Actualizar un curso
    destroy: Eliminar un curso
    """
    queryset = Course.objects.select_related(
        'instructor', 'category', 'difficulty_level', 'status'
    ).prefetch_related('lessons').all()
    serializer_class = CourseSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category', 'difficulty_level', 'status', 'instructor', 'language']
    search_fields = ['title', 'description', 'requirements', 'learning_objectives']
    ordering_fields = ['created_at', 'price', 'title', 'published_at']
    lookup_field = 'slug'
    
    def get_serializer_class(self): # pyright: ignore[reportIncompatibleMethodOverride]
        if self.action == 'list':
            return CourseListSerializer
        elif self.action in ['create', 'update', 'partial_update']:
            return CourseCreateUpdateSerializer
        return CourseSerializer
    
    @swagger_auto_schema(
        operation_description="Listar solo cursos publicados",
        responses={200: CourseListSerializer(many=True)}
    )
    @action(detail=False, methods=['get'])
    def published(self, request):
        """Obtener solo cursos publicados"""
        courses = self.queryset.filter(published_at__isnull=False)
        serializer = CourseListSerializer(courses, many=True)
        return Response(serializer.data)
    
    @swagger_auto_schema(
        operation_description="Obtener las lecciones de un curso",
        responses={200: LessonListSerializer(many=True)}
    )
    @action(detail=True, methods=['get'])
    def lessons(self, request, slug=None):
        """Obtener las lecciones de un curso"""
        course = self.get_object()
        lessons = course.lessons.select_related('lesson_type').all()
        serializer = LessonListSerializer(lessons, many=True)
        return Response(serializer.data)
    
    @swagger_auto_schema(
        operation_description="Obtener los comentarios/reseñas de un curso",
        responses={200: CommentListSerializer(many=True)}
    )
    @action(detail=True, methods=['get'])
    def comments(self, request, slug=None):
        """Obtener los comentarios de un curso"""
        course = self.get_object()
        comments = course.comments.select_related('user').all()
        serializer = CommentListSerializer(comments, many=True)
        return Response(serializer.data)
    
    @swagger_auto_schema(
        operation_description="Obtener las inscripciones de un curso",
        responses={200: EnrollmentListSerializer(many=True)}
    )
    @action(detail=True, methods=['get'])
    def enrollments(self, request, slug=None):
        """Obtener las inscripciones de un curso"""
        course = self.get_object()
        enrollments = course.enrollments.select_related('user', 'status').all()
        serializer = EnrollmentListSerializer(enrollments, many=True)
        return Response(serializer.data)
    
    @swagger_auto_schema(
        operation_description="Obtener estadísticas del curso",
        responses={200: openapi.Response('Estadísticas del curso')}
    )
    @action(detail=True, methods=['get'])
    def stats(self, request, slug=None):
        """Obtener estadísticas del curso"""
        course = self.get_object()
        
        # Calcular estadísticas
        total_enrollments = course.enrollments.count()
        active_enrollments = course.enrollments.filter(
            status__status_name__iexact='active'
        ).count()
        completed_enrollments = course.enrollments.filter(
            status__status_name__iexact='completed'
        ).count()
        
        reviews = course.comments.filter(is_review=True, rating__isnull=False)
        avg_rating = None
        if reviews.exists():
            avg_rating = round(sum(r.rating for r in reviews) / reviews.count(), 2)
        
        stats = {
            'total_enrollments': total_enrollments,
            'active_enrollments': active_enrollments,
            'completed_enrollments': completed_enrollments,
            'total_lessons': course.lessons.count(),
            'total_reviews': reviews.count(),
            'average_rating': avg_rating,
            'total_duration_hours': course.duration_hours,
        }
        
        return Response(stats)


# ==================== LESSONS ====================

class LessonViewSet(viewsets.ModelViewSet):
    """
    ViewSet para gestionar lecciones.
    """
    queryset = Lesson.objects.select_related('course', 'lesson_type').all()
    serializer_class = LessonSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['course', 'lesson_type', 'is_published', 'is_free']
    search_fields = ['title', 'description', 'content']
    ordering_fields = ['order_index', 'created_at', 'duration_minutes']
    
    def get_serializer_class(self): # pyright: ignore[reportIncompatibleMethodOverride]
        if self.action == 'list':
            return LessonListSerializer
        return LessonSerializer


class LessonProgressViewSet(viewsets.ModelViewSet):
    """
    ViewSet para gestionar el progreso de lecciones.
    """
    queryset = LessonProgress.objects.select_related('enrollment__user', 'lesson').all()
    serializer_class = LessonProgressSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['enrollment', 'lesson', 'is_completed']
    
    @swagger_auto_schema(
        operation_description="Marcar lección como completada",
        responses={200: LessonProgressSerializer()}
    )
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Marcar una lección como completada"""
        progress = self.get_object()
        progress.is_completed = True
        progress.completed_at = timezone.now()
        progress.save()
        
        # Actualizar progreso del enrollment
        enrollment = progress.enrollment
        total_lessons = enrollment.course.lessons.count()
        completed_lessons = enrollment.lesson_progress.filter(is_completed=True).count()
        
        if total_lessons > 0:
            enrollment.progress_percentage = (completed_lessons / total_lessons) * 100
            enrollment.save()
        
        serializer = LessonProgressSerializer(progress)
        return Response(serializer.data)


# ==================== ENROLLMENTS ====================

class EnrollmentViewSet(viewsets.ModelViewSet):
    """
    ViewSet para gestionar inscripciones.
    """
    queryset = Enrollment.objects.select_related(
        'user', 'course', 'status', 'current_lesson'
    ).all()
    serializer_class = EnrollmentSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['user', 'course', 'status']
    search_fields = ['user__username', 'course__title']
    ordering_fields = ['enrolled_at', 'progress_percentage', 'last_accessed_at']
    
    def get_serializer_class(self): # pyright: ignore[reportIncompatibleMethodOverride]
        if self.action == 'create':
            return EnrollmentCreateSerializer
        elif self.action == 'list':
            return EnrollmentListSerializer
        return EnrollmentSerializer
    
    def perform_create(self, serializer):
        """Al crear inscripción, crear progreso para cada lección"""
        enrollment = serializer.save()
        
        # Crear registros de progreso para todas las lecciones
        lessons = enrollment.course.lessons.all()
        for lesson in lessons:
            LessonProgress.objects.get_or_create(
                enrollment=enrollment,
                lesson=lesson
            )
    
    @swagger_auto_schema(
        operation_description="Actualizar el progreso de una inscripción",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'progress_percentage': openapi.Schema(
                    type=openapi.TYPE_NUMBER,
                    description='Porcentaje de progreso (0-100)'
                ),
            }
        ),
        responses={200: EnrollmentSerializer()}
    )
    @action(detail=True, methods=['patch'])
    def update_progress(self, request, pk=None):
        """Actualizar el progreso de una inscripción manualmente"""
        enrollment = self.get_object()
        progress = request.data.get('progress_percentage')
        
        if progress is not None:
            try:
                progress = float(progress)
                if 0 <= progress <= 100:
                    enrollment.progress_percentage = progress
                    
                    # Si llega a 100%, marcar como completado
                    if progress == 100:
                        completed_status = EnrollmentStatus.objects.filter(
                            status_name__iexact='completed'
                        ).first()
                        if completed_status:
                            enrollment.status = completed_status
                        enrollment.completed_at = timezone.now()
                    
                    enrollment.save()
                    serializer = EnrollmentSerializer(enrollment)
                    return Response(serializer.data)
                else:
                    return Response(
                        {'error': 'El progreso debe estar entre 0 y 100'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            except ValueError:
                return Response(
                    {'error': 'El progreso debe ser un número'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        return Response(
            {'error': 'Se requiere el campo progress_percentage'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    @swagger_auto_schema(
        operation_description="Obtener el progreso detallado de lecciones",
        responses={200: LessonProgressSerializer(many=True)}
    )
    @action(detail=True, methods=['get'])
    def lesson_progress(self, request, pk=None):
        """Obtener el progreso de todas las lecciones de la inscripción"""
        enrollment = self.get_object()
        progress = enrollment.lesson_progress.select_related('lesson').all()
        serializer = LessonProgressSerializer(progress, many=True)
        return Response(serializer.data)
    
    @swagger_auto_schema(
        operation_description="Actualizar lección actual",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'lesson_id': openapi.Schema(
                    type=openapi.TYPE_INTEGER,
                    description='ID de la lección'
                ),
            }
        ),
        responses={200: EnrollmentSerializer()}
    )
    @action(detail=True, methods=['patch'])
    def update_current_lesson(self, request, pk=None):
        """Actualizar la lección actual del usuario"""
        enrollment = self.get_object()
        lesson_id = request.data.get('lesson_id')
        
        if lesson_id:
            try:
                lesson = Lesson.objects.get(id=lesson_id, course=enrollment.course)
                enrollment.current_lesson = lesson
                enrollment.save()
                serializer = EnrollmentSerializer(enrollment)
                return Response(serializer.data)
            except Lesson.DoesNotExist:
                return Response(
                    {'error': 'Lección no encontrada o no pertenece al curso'},
                    status=status.HTTP_404_NOT_FOUND
                )
        
        return Response(
            {'error': 'Se requiere el campo lesson_id'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    @swagger_auto_schema(
        operation_description="Cancelar inscripción",
        responses={200: EnrollmentSerializer()}
    )
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancelar una inscripción"""
        enrollment = self.get_object()
        cancelled_status = EnrollmentStatus.objects.filter(
            status_name__iexact='cancelled'
        ).first()
        
        if cancelled_status:
            enrollment.status = cancelled_status
            enrollment.save()
            serializer = EnrollmentSerializer(enrollment)
            return Response(serializer.data)
        
        return Response(
            {'error': 'Estado de cancelación no encontrado'},
            status=status.HTTP_404_NOT_FOUND
        )


# ==================== COMMENTS ====================

class CommentViewSet(viewsets.ModelViewSet):
    """
    ViewSet para gestionar comentarios y reseñas.
    
    list: Listar todos los comentarios
    create: Crear un nuevo comentario
    retrieve: Obtener detalles de un comentario
    update: Actualizar un comentario
    destroy: Eliminar un comentario
    """
    queryset = Comment.objects.select_related('user', 'course').all()
    serializer_class = CommentSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['user', 'course', 'rating', 'is_review']
    search_fields = ['content', 'user__username', 'course__title']
    ordering_fields = ['created_at', 'rating']
    
    def get_serializer_class(self): # pyright: ignore[reportIncompatibleMethodOverride]
        if self.action == 'list':
            return CommentListSerializer
        return CommentSerializer
    
    @swagger_auto_schema(
        operation_description="Listar solo reseñas con calificación",
        responses={200: CommentListSerializer(many=True)}
    )
    @action(detail=False, methods=['get'])
    def reviews(self, request):
        """Obtener solo reseñas (comentarios con rating)"""
        reviews = self.queryset.filter(is_review=True, rating__isnull=False)
        serializer = CommentListSerializer(reviews, many=True)
        return Response(serializer.data)