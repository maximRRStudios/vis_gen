# Руководство по развёртыванию в продакшене

Это руководство описывает шаги для развёртывания VisGen в production‑среде с высокой доступностью, мониторингом и отказоустойчивостью.

## Предварительные требования

- **Docker** и **Docker Compose** (для простого развёртывания) или **Kubernetes** (для оркестрации).
- **PostgreSQL 15+** (рекомендуется managed service, например AWS RDS, Google Cloud SQL).
- **Redis** (рекомендуется managed service, например AWS ElastiCache, Google Memorystore).
- **API ключ Fal.ai** с достаточным лимитом запросов.
- **Доменное имя** и SSL сертификат (например, от Let's Encrypt).

## Варианты развёртывания

### 1. Docker Compose (для небольших инсталляций)

Используйте готовый `docker-compose.yml` с небольшими изменениями для production.

#### Шаги:

1. Клонируйте репозиторий:
   ```bash
   git clone <repository-url>
   cd vis_gen
   ```

2. Создайте файл `.env.production` на основе `.env.example`:
   ```bash
   cp .env.example .env.production
   ```

3. Отредактируйте `.env.production`, установите реальные значения:
   - `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` – параметры production PostgreSQL.
   - `REDIS_URL` – URL production Redis.
   - `EXTERNAL_FAL_API_KEY` – ваш production ключ Fal.ai.
   - `LOGGING_LEVEL=INFO` или `WARNING`.
   - `LOGGING_JSON_FORMAT=true` (для структурированных логов).
   - `METRICS_ENABLED=true`.
   - `APP_MODE=api` (или `worker` для отдельных нод).

4. Запустите сервисы:
   ```bash
   docker-compose --env-file .env.production up -d
   ```

5. Проверьте логи:
   ```bash
   docker-compose logs -f api
   ```

#### Масштабирование:
   ```bash
   docker-compose up -d --scale api=3 --scale worker=2
   ```

### 2. Kubernetes (рекомендуется для production)

Используйте Helm чарт или raw манифесты.

#### Структура манифестов:

- **Deployment** для API сервиса.
- **Deployment** для фоновых воркеров (generation_worker, webhook_worker).
- **Service** для балансировки трафика на API.
- **ConfigMap** и **Secret** для конфигурации.
- **PersistentVolumeClaim** для логов (опционально).
- **HorizontalPodAutoscaler** для автоматического масштабирования.

#### Пример Deployment для API:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: visgen-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: visgen
      component: api
  template:
    metadata:
      labels:
        app: visgen
        component: api
    spec:
      containers:
      - name: api
        image: your-registry/visgen:latest
        ports:
        - containerPort: 8000
        envFrom:
        - configMapRef:
            name: visgen-config
        - secretRef:
            name: visgen-secrets
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
```

#### Настройка ConfigMap и Secret:

Создайте ConfigMap для несекретных переменных:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: visgen-config
data:
  DB_HOST: "postgres-production.example.com"
  DB_NAME: "vis_gen"
  LOGGING_LEVEL: "INFO"
  METRICS_ENABLED: "true"
```

Создайте Secret для чувствительных данных:
```bash
kubectl create secret generic visgen-secrets \
  --from-literal=DB_PASSWORD='your-password' \
  --from-literal=EXTERNAL_FAL_API_KEY='your-fal-key' \
  --from-literal=EXTERNAL_PAYMENT_WEBHOOK_SECRET='your-webhook-secret'
```

#### Ingress:

Настройте Ingress для доступа к API:
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: visgen-ingress
  annotations:
    cert-manager.io/cluster-issuer: "letsencrypt-prod"
    nginx.ingress.kubernetes.io/rewrite-target: /
spec:
  tls:
  - hosts:
    - api.visgen.example.com
    secretName: visgen-tls
  rules:
  - host: api.visgen.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: visgen-api
            port:
              number: 8000
```

### 3. Облачные платформы

#### AWS (EKS + RDS + ElastiCache)

1. Создайте кластер EKS.
2. Разверните PostgreSQL через RDS (или используйте Aurora).
3. Создайте Redis через ElastiCache.
4. Настройте IAM роли для доступа к секретам (Secrets Manager).
5. Разверните приложение через EKS, используя вышеуказанные манифесты.

#### Google Cloud (GKE + Cloud SQL + Memorystore)

Аналогично, используйте managed сервисы Google.

## Настройка базы данных

### Миграции

В production используйте Alembic для управления миграциями:

1. Создайте миграцию при изменении моделей:
   ```bash
   alembic revision --autogenerate -m "Описание изменений"
   ```

2. Примените миграции при развёртывании:
   ```bash
   alembic upgrade head
   ```

   В Kubernetes можно использовать Job для применения миграций перед запуском приложения.

### Резервное копирование

Настройте регулярные бэкапы PostgreSQL (например, через pg_dump или managed backup от облачного провайдера). Храните бэкапы минимум 7 дней.

## Мониторинг и логирование

### Prometheus + Grafana

1. Установите Prometheus и Grafana в кластере (например, через Helm).
2. Настройте ServiceMonitor для сбора метрик с VisGen:
   ```yaml
   apiVersion: monitoring.coreos.com/v1
   kind: ServiceMonitor
   metadata:
     name: visgen-monitor
   spec:
     selector:
       matchLabels:
         app: visgen
         component: api
     endpoints:
     - port: http
       path: /metrics
       interval: 15s
   ```

3. Импортируйте готовые дашборды Grafana (см. `grafana/dashboards/`).

### Логирование

- Включите `LOGGING_JSON_FORMAT=true` для структурированных логов.
- Направляйте логи в централизованную систему: **ELK Stack**, **Loki**, **Cloud Logging** (GCP) или **CloudWatch Logs** (AWS).
- Настройте ротацию логов (уже встроено через `LOGGING_MAX_FILE_SIZE` и `LOGGING_BACKUP_COUNT`).

### Алёртинг

Настройте алерты в Prometheus Alertmanager на ключевые метрики:
- Высокая частота ошибок (`errors_total`).
- Низкий баланс пользователей (`user_balance`).
- Высокое время ответа (`http_request_duration_seconds`).
- Все провайдеры неработоспособны (`provider_status`).

## Безопасность

### API ключи

- Храните API ключи Fal.ai в Secrets Manager / Vault.
- Регулярно ротируйте ключи (раз в 3–6 месяцев).
- Используйте разные ключи для staging и production.

### Сеть

- Ограничьте доступ к БД и Redis только с IP адресов приложения.
- Используйте VPC/Private Subnet для изоляции.
- Настройте Security Groups / Firewall правила.

### HTTPS

Обязательно используйте HTTPS для всех внешних endpoint. Настройте автоматическое обновление SSL сертификатов (Let's Encrypt через cert-manager).

### Rate Limiting

Убедитесь, что rate limiting включён (`RATE_LIMIT_RATE_LIMIT=10/minute`). Для распределённого rate limiting используйте Redis (`RATE_LIMIT_STORAGE_URL=redis://...`).

## Резервное копирование и восстановление

### Данные

1. **PostgreSQL**: ежедневные полные бэкапы + WAL архивирование.
2. **Redis**: периодические снапшоты (если используется для важных данных).
3. **Логи**: храните в течение 30 дней для аудита.

### Восстановление

1. Восстановите БД из последнего бэкапа.
2. Разверните приложение с предыдущей версией образа (tag).
3. Проверьте целостность данных.

## Обновление версий

Рекомендуемый процесс обновления:

1. Протестируйте новую версию в staging среде.
2. Создайте бэкап production БД.
3. Разверните новую версию с помощью blue‑green или canary деплоя.
4. Мониторьте метрики и логи на предмет ошибок.
5. Если всё стабильно, переключите трафик на новую версию.
6. Удалите старые replicas.

## Производительность и масштабирование

### Настройки PostgreSQL

- Увеличьте `max_connections` (минимум 100).
- Настройте индексы на часто запрашиваемые поля (`user_id`, `status`, `created_at`).
- Рассмотрите использование read replicas для снижения нагрузки.

### Настройки Redis

- Используйте Redis Cluster при необходимости масштабирования.
- Настройте persistence (RDB/AOF) в зависимости от требований к durability.

### Horizontal Pod Autoscaler (Kubernetes)

Настройте HPA для автоматического масштабирования по CPU/памяти или кастомным метрикам:
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: visgen-api-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: visgen-api
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

## Устранение неполадок

### Проверка здоровья

- Эндпоинт `/health` возвращает статус `healthy`?
- Prometheus метрики доступны?
- Логи не содержат критических ошибок?

### Распространённые проблемы

1. **Ошибки подключения к БД**: проверьте сетевые правила, credentials, доступность хоста.
2. **Fal.ai API недоступен**: проверьте баланс ключа, лимиты, сетевой доступ.
3. **Rate limiting слишком строгий**: увеличьте `RATE_LIMIT_RATE_LIMIT` или отключите для внутренних IP.
4. **Высокая загрузка CPU**: проверьте оптимизацию запросов к БД, добавьте индексы.
5. **Dead letter queue растёт**: исследуйте причины сбоев генерации (логи задач).

### Логи

Используйте структурированные логи для поиска ошибок:
```bash
kubectl logs deployment/visgen-api --tail=100 | jq '.'
```

## Дальнейшие шаги

- Настройте CI/CD пайплайн для автоматического развёртывания.
- Внедрите chaos engineering для проверки отказоустойчивости.
- Регулярно проводите нагрузочное тестирование.
- Обновляйте зависимости и базовый образ (security patches).