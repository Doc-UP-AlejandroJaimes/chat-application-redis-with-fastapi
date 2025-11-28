# Chat Application - Real-Time Messaging System

## Descripción del Proyecto

Esta aplicación es un sistema de mensajería instantánea uno a uno (one-to-one) construido con FastAPI, PostgreSQL y Redis. El sistema permite a los usuarios registrarse, autenticarse y mantener conversaciones en tiempo real mediante WebSockets, garantizando la persistencia de todos los mensajes en una base de datos relacional.

## Arquitectura del Sistema

### Stack Tecnológico

- **Backend Framework**: FastAPI 0.115.4
- **Base de Datos**: PostgreSQL (Neon Cloud)
- **Caché**: Redis 7
- **ORM**: SQLAlchemy 2.0.23
- **Autenticación**: JWT (JSON Web Tokens) con bcrypt
- **Validación**: Pydantic 2.5.0
- **Protocolo en Tiempo Real**: WebSockets

### Componentes Principales

#### 1. FastAPI Application
Servidor de aplicaciones asíncrono que maneja:
- Endpoints REST API para autenticación y consulta de mensajes
- Conexiones WebSocket para comunicación en tiempo real
- Middleware CORS para solicitudes cross-origin
- Validación automática de datos con Pydantic

#### 2. PostgreSQL Database
Base de datos relacional que almacena:
- **Tabla users**: Información de usuarios (credenciales, email, timestamps)
- **Tabla messages**: Historial completo de mensajes con referencias a remitente y destinatario

#### 3. Redis Cache
Sistema de caché en memoria que proporciona:
- Almacenamiento temporal de mensajes recientes (TTL: 1 hora)
- Reducción de consultas a la base de datos principal
- Respuesta rápida para conversaciones activas

## Justificación del Uso de Redis

### Problema de Rendimiento

En un sistema de mensajería, las consultas más frecuentes son las solicitudes de historial de conversaciones recientes. Sin un sistema de caché, cada solicitud requeriría:
1. Conexión a PostgreSQL
2. Ejecución de consultas JOIN entre tablas
3. Ordenamiento y filtrado de resultados
4. Transferencia de datos desde la base de datos

Este proceso puede generar latencia significativa, especialmente bajo carga concurrente.

### Solución con Redis

Redis actúa como capa de caché entre la aplicación y PostgreSQL, proporcionando:

#### Ventajas de Rendimiento
- **Latencia reducida**: Redis opera en memoria RAM, ofreciendo tiempos de respuesta en microsegundos vs. milisegundos de PostgreSQL
- **Reducción de carga**: Las consultas frecuentes se resuelven desde caché, disminuyendo la carga en la base de datos principal
- **Escalabilidad**: Permite manejar mayor número de usuarios concurrentes sin degradar el rendimiento

#### Estrategia de Caché Implementada
1. **Cache-Aside Pattern**: La aplicación consulta primero Redis; si no encuentra datos, consulta PostgreSQL y actualiza el caché
2. **TTL (Time To Live)**: Los mensajes en caché expiran después de 1 hora, asegurando datos relativamente frescos sin ocupar memoria indefinidamente
3. **Invalidación selectiva**: El caché se puede limpiar manualmente para conversaciones específicas

#### Casos de Uso Óptimos
- Usuarios activos que consultan repetidamente el mismo historial de conversación
- Conversaciones con alta frecuencia de mensajes
- Aplicaciones con múltiples instancias de servidor (preparado para pub/sub en el futuro)

## Estructura del Proyecto

```
chat-application/
├── app/
│   ├── __init__.py
│   ├── main.py              # Punto de entrada de la aplicación FastAPI
│   ├── database.py          # Configuración de PostgreSQL y SQLAlchemy
│   ├── redis_client.py      # Cliente Redis y funciones de caché
│   ├── models.py            # Modelos ORM (User, Message)
│   ├── schemas.py           # Esquemas Pydantic para validación
│   └── routers/
│       ├── __init__.py
│       ├── auth.py          # Endpoints de autenticación
│       ├── chat.py          # Endpoints de mensajes e historial
│       └── websocket.py     # Gestión de conexiones WebSocket
├── requirements.txt         # Dependencias del proyecto
├── .env.example            # Plantilla de variables de entorno
├── test_client.html        # Cliente web de prueba
└── README.md
```

## Requisitos Previos

- Python 3.11 o superior
- Docker (para Redis)
- Cuenta en Neon (o instancia PostgreSQL alternativa)
- Navegador web moderno (para el cliente de prueba)

## Instalación y Configuración

### Paso 1: Clonar el Repositorio

```bash
git clone <repository-url>
cd chat-application
```

### Paso 2: Crear Entorno Virtual

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

### Paso 3: Instalar Dependencias

```bash
pip install -r requirements.txt
```

### Paso 4: Configurar Variables de Entorno

Crear archivo `.env` en la raíz del proyecto:

```env
DATABASE_URL=postgresql://usuario:password@host:puerto/database?sslmode=require
REDIS_URL=redis://localhost:6379
SECRET_KEY=clave-secreta-segura-para-jwt
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

**Nota**: Para PostgreSQL en Neon, utilizar la cadena de conexión proporcionada por la plataforma.

### Paso 5: Iniciar Redis

```bash
docker run --name chat-redis -p 6379:6379 -d redis:7
```

Verificar que Redis está ejecutándose:

```bash
docker ps
```

### Paso 6: Ejecutar la Aplicación

```bash
fastapi dev app/main.py
```

La aplicación estará disponible en:
- API: http://localhost:8000
- Documentación interactiva: http://localhost:8000/docs
- Documentación alternativa: http://localhost:8000/redoc

## Endpoints de la API

### Autenticación

#### POST /auth/register
Registra un nuevo usuario en el sistema.

**Request Body:**
```json
{
  "username": "usuario_ejemplo",
  "email": "usuario@ejemplo.com",
  "password": "contraseña_segura"
}
```

**Response:**
```json
{
  "id": 1,
  "username": "usuario_ejemplo",
  "email": "usuario@ejemplo.com",
  "created_at": "2025-11-28T18:00:00.000000"
}
```

#### POST /auth/login
Autentica un usuario y devuelve un token JWT.

**Request Body:**
```json
{
  "username": "usuario_ejemplo",
  "password": "contraseña_segura"
}
```

**Response:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "user_id": 1,
  "username": "usuario_ejemplo"
}
```

#### GET /auth/users
Obtiene la lista de todos los usuarios registrados (endpoint de desarrollo).

### Mensajería

#### GET /chat/messages/{other_user_id}
Obtiene el historial de mensajes entre el usuario actual y otro usuario.

**Query Parameters:**
- `current_user_id`: ID del usuario que realiza la consulta
- `other_user_id`: ID del usuario con quien se mantiene la conversación
- `limit`: Número máximo de mensajes a retornar (default: 50)
- `offset`: Desplazamiento para paginación (default: 0)

**Response:**
```json
[
  {
    "id": 1,
    "sender_id": 1,
    "receiver_id": 2,
    "content": "Mensaje de ejemplo",
    "created_at": "2025-11-28T18:00:00.000000",
    "is_read": 1
  }
]
```

#### GET /chat/conversations/{user_id}
Obtiene todas las conversaciones de un usuario con información resumida.

**Response:**
```json
[
  {
    "user_id": 2,
    "username": "otro_usuario",
    "last_message": "Último mensaje de la conversación",
    "last_message_time": "2025-11-28T18:00:00.000000",
    "unread_count": 3
  }
]
```

### WebSocket

#### WS /ws/{user_id}
Establece una conexión WebSocket para mensajería en tiempo real.

**Mensaje enviado por el cliente:**
```json
{
  "receiver_id": 2,
  "content": "Contenido del mensaje"
}
```

**Mensaje recibido por el cliente:**
```json
{
  "type": "message",
  "id": 1,
  "sender_id": 1,
  "receiver_id": 2,
  "content": "Contenido del mensaje",
  "timestamp": "2025-11-28T18:00:00.000000",
  "is_read": 0
}
```

## Modelo de Datos

### Tabla: users

| Campo | Tipo | Descripción |
|-------|------|-------------|
| id | INTEGER (PK) | Identificador único del usuario |
| username | VARCHAR(50) UNIQUE | Nombre de usuario único |
| email | VARCHAR(100) UNIQUE | Correo electrónico único |
| hashed_password | VARCHAR(255) | Contraseña hasheada con bcrypt |
| created_at | TIMESTAMP | Fecha de registro |

### Tabla: messages

| Campo | Tipo | Descripción |
|-------|------|-------------|
| id | INTEGER (PK) | Identificador único del mensaje |
| sender_id | INTEGER (FK) | Referencia al usuario remitente |
| receiver_id | INTEGER (FK) | Referencia al usuario destinatario |
| content | TEXT | Contenido del mensaje |
| created_at | TIMESTAMP | Fecha y hora de creación |
| is_read | INTEGER | Estado de lectura (0: no leído, 1: leído) |

## Flujo de Datos

### Envío de Mensaje

1. Usuario A se conecta al WebSocket `/ws/{user_id_A}`
2. Usuario A envía mensaje JSON con `receiver_id` y `content`
3. Servidor valida la existencia de ambos usuarios
4. Servidor guarda el mensaje en PostgreSQL
5. Servidor cachea el mensaje en Redis (TTL: 1 hora)
6. Si Usuario B está conectado, recibe el mensaje inmediatamente vía WebSocket
7. Servidor envía confirmación a Usuario A

### Consulta de Historial

1. Cliente solicita `GET /chat/messages/{other_user_id}`
2. Servidor consulta primero Redis por mensajes cacheados
3. Si hay caché válido y `offset=0`, retorna desde Redis
4. Si no hay caché o hay paginación, consulta PostgreSQL
5. Servidor marca mensajes como leídos en PostgreSQL
6. Servidor retorna mensajes ordenados por fecha (más recientes primero)

## Cliente de Prueba

El archivo `test_client.html` proporciona una interfaz web para probar la funcionalidad del sistema.

### Uso del Cliente de Prueba

1. Abrir el archivo en un navegador web
2. Ingresar el ID del usuario actual en "Your User ID"
3. Ingresar el ID del destinatario en "Receiver User ID"
4. Hacer clic en "Connect" para establecer conexión WebSocket y cargar historial
5. Escribir mensajes en el campo de texto y presionar "Send" o Enter

### Funcionalidades del Cliente

- Carga automática de historial de mensajes al conectar
- Visualización en tiempo real de mensajes entrantes
- Distinción visual entre mensajes enviados y recibidos
- Marcas de tiempo en cada mensaje
- Botón manual para recargar historial
- Indicadores de estado de conexión

## Seguridad

### Autenticación y Autorización

- **Hash de Contraseñas**: Implementación de bcrypt con salt automático
- **JWT Tokens**: Tokens con expiración configurable (default: 30 minutos)
- **Algoritmo**: HS256 para firma de tokens
- **Secret Key**: Variable de entorno para evitar exposición en código

### Conexión a Base de Datos

- **SSL/TLS**: Conexión segura a PostgreSQL (sslmode=require para Neon)
- **Connection Pooling**: Gestión eficiente de conexiones con límites configurables
- **Prepared Statements**: Protección contra inyección SQL mediante ORM

### Validación de Datos

- **Pydantic Schemas**: Validación automática de tipos y formatos
- **Email Validation**: Verificación de formato de correo electrónico
- **Input Sanitization**: Limpieza automática de entradas de usuario

## Mantenimiento y Monitoreo

### Logs del Sistema

La aplicación genera logs para:
- Conexiones y desconexiones de WebSocket
- Errores de autenticación
- Consultas a caché (hit/miss de Redis)
- Errores de base de datos

### Comandos Útiles

Verificar estado de Redis:
```bash
docker exec -it chat-redis redis-cli PING
```

Ver mensajes cacheados:
```bash
docker exec -it chat-redis redis-cli
> KEYS chat:*
> LRANGE chat:1:2 0 -1
```

Limpiar caché de Redis:
```bash
docker exec -it chat-redis redis-cli FLUSHALL
```

Conectar a PostgreSQL (Neon):
```bash
psql "postgresql://usuario:password@host/database?sslmode=require"
```

Consultar usuarios:
```sql
SELECT * FROM users;
```

Consultar mensajes:
```sql
SELECT m.id, u1.username as sender, u2.username as receiver, m.content, m.created_at
FROM messages m
JOIN users u1 ON m.sender_id = u1.id
JOIN users u2 ON m.receiver_id = u2.id
ORDER BY m.created_at DESC
LIMIT 20;
```

## Consideraciones de Producción

### Escalabilidad

- Implementar Redis Pub/Sub para múltiples instancias de servidor
- Configurar réplicas de lectura en PostgreSQL
- Utilizar balanceador de carga con sticky sessions para WebSocket

### Monitoreo

- Implementar logging estructurado (JSON)
- Configurar alertas para errores críticos
- Monitorear métricas: conexiones activas, latencia, tasa de errores

### Seguridad Adicional

- Implementar rate limiting por IP y por usuario
- Añadir HTTPS/WSS en producción
- Configurar CORS con orígenes específicos (no usar wildcard)
- Implementar rotación de SECRET_KEY

### Backup y Recuperación

- Configurar backups automáticos de PostgreSQL
- Habilitar persistencia en Redis (AOF o RDB) si se requiere
- Documentar procedimientos de recuperación ante desastres

## Troubleshooting

### Error de Conexión a PostgreSQL

**Síntoma**: `connection to server at "localhost" ... failed`

**Solución**:
- Verificar que DATABASE_URL en `.env` apunta a la instancia correcta
- Confirmar que el archivo `.env` existe en la raíz del proyecto
- Instalar `python-dotenv` si no está presente

### Error de bcrypt

**Síntoma**: `bcrypt: no backends available`

**Solución**:
```bash
pip install bcrypt==3.2.2
pip install passlib==1.7.4
```

### Redis Connection Refused

**Síntoma**: `ConnectionRefusedError: [Errno 111] Connection refused`

**Solución**:
```bash
docker ps  # Verificar que Redis está ejecutándose
docker start chat-redis  # Iniciar si está detenido
docker run --name chat-redis -p 6379:6379 -d redis:7  # Crear si no existe
```

### WebSocket No Se Conecta

**Síntoma**: Error de conexión en cliente web

**Solución**:
- Verificar que la aplicación FastAPI está ejecutándose
- Confirmar que el puerto es correcto (default: 8000)
- Revisar configuración CORS en `main.py`
- Verificar que el User ID existe en la base de datos

## Contacto y Soporte

Para reportar problemas o solicitar funcionalidades, utilizar el sistema de issues del repositorio.