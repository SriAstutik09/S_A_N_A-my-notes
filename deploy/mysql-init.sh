#!/bin/bash
set -euo pipefail

echo "[mysql-init] Membuat 4 database terisolasi (utf8mb4) dan 4 user khusus per service..."

mysql -u root -p"${MYSQL_ROOT_PASSWORD}" <<-EOSQL
    CREATE DATABASE IF NOT EXISTS \`web_db\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
    CREATE DATABASE IF NOT EXISTS \`auth_db\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
    CREATE DATABASE IF NOT EXISTS \`notes_db\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
    CREATE DATABASE IF NOT EXISTS \`finance_db\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

    CREATE USER IF NOT EXISTS 'web_user'@'%' IDENTIFIED BY '${WEB_DB_PASSWORD}';
    ALTER USER 'web_user'@'%' IDENTIFIED BY '${WEB_DB_PASSWORD}';
    GRANT ALL PRIVILEGES ON \`web_db\`.* TO 'web_user'@'%';

    CREATE USER IF NOT EXISTS 'auth_user'@'%' IDENTIFIED BY '${AUTH_DB_PASSWORD}';
    ALTER USER 'auth_user'@'%' IDENTIFIED BY '${AUTH_DB_PASSWORD}';
    GRANT ALL PRIVILEGES ON \`auth_db\`.* TO 'auth_user'@'%';

    CREATE USER IF NOT EXISTS 'notes_user'@'%' IDENTIFIED BY '${NOTES_DB_PASSWORD}';
    ALTER USER 'notes_user'@'%' IDENTIFIED BY '${NOTES_DB_PASSWORD}';
    GRANT ALL PRIVILEGES ON \`notes_db\`.* TO 'notes_user'@'%';

    CREATE USER IF NOT EXISTS 'finance_user'@'%' IDENTIFIED BY '${FINANCE_DB_PASSWORD}';
    ALTER USER 'finance_user'@'%' IDENTIFIED BY '${FINANCE_DB_PASSWORD}';
    GRANT ALL PRIVILEGES ON \`finance_db\`.* TO 'finance_user'@'%';

    FLUSH PRIVILEGES;
EOSQL

echo "[mysql-init] Keempat database dan user terisolasi berhasil disiapkan."
