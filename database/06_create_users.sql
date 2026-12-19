-- =============================================================================
-- AutoCare Pro — Користувачі, ролі та API-ключі (Рівень 3)
-- Файл: database/06_create_users.sql
-- =============================================================================

-- Таблиця користувачів вебзастосунку
CREATE TABLE IF NOT EXISTS users (
    user_id       SERIAL PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE CHECK (LENGTH(TRIM(username)) >= 3),
    email         VARCHAR(120) NOT NULL UNIQUE CHECK (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
    full_name     VARCHAR(120) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role          VARCHAR(20)  NOT NULL DEFAULT 'viewer'
                  CHECK (role IN ('admin', 'manager', 'mechanic', 'viewer')),
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login    TIMESTAMP
);

-- Таблиця API-ключів для зовнішньої інтеграції
CREATE TABLE IF NOT EXISTS api_keys (
    key_id     SERIAL PRIMARY KEY,
    user_id    INT          NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    api_key    VARCHAR(64)  NOT NULL UNIQUE,
    label      VARCHAR(100) NOT NULL,
    is_active  BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
CREATE INDEX IF NOT EXISTS idx_api_keys_user_id ON api_keys(user_id);

-- Тестові облікові записи (хеші PBKDF2-SHA256 через Werkzeug):
--   admin    / admin123    (повний доступ, бекапи, аудит, користувачі)
--   manager  / manager123  (управління замовленнями, клієнтами, складом, звітами)
--   mechanic / mechanic123 (перегляд та оновлення статусів замовлень)
--   viewer   / viewer123   (тільки перегляд)
INSERT INTO users (username, email, full_name, password_hash, role) VALUES
('admin',    'admin@autocare.com',    'Адміністратор Системи', 'pbkdf2:sha256:600000$ZInUZqAw8jHk6Tto$28c16ec27b75657f3833af3c537bd0ec85123076a42a92605860f391495f7386', 'admin'),
('manager',  'manager@autocare.com',  'Ольга Менеджер',        'pbkdf2:sha256:600000$LT3AthdLtBRkuwlt$6dde5cf4d802e6b3e04e0f66fb162533d6490accbeacb27748ecc52eef0b7faa', 'manager'),
('mechanic', 'mechanic@autocare.com', 'Василь Романюк',        'pbkdf2:sha256:600000$dVSy0EO1zwz5JWxG$87655e35ea7cd3ad14728d816830a53c84abf4f4a5339265f3b042c54a236d68', 'mechanic'),
('viewer',   'viewer@autocare.com',   'Гостьовий Перегляд',    'pbkdf2:sha256:600000$zTKFwvXGg86WEj6x$857b9881dc60a107f191445da35e8e11a0ce8f1519f8b7cdedd29b99bfa319cb', 'viewer')
ON CONFLICT (username) DO NOTHING;

-- Демонстраційний API-ключ для адміністратора
INSERT INTO api_keys (user_id, api_key, label)
SELECT user_id, 'autocare-dev-api-key-2026', 'Основний ключ інтеграції'
FROM users
WHERE username = 'admin'
ON CONFLICT (api_key) DO NOTHING;
