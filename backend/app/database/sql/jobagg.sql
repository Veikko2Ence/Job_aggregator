CREATE DATABASE IF NOT EXISTS jobagg
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;
USE jobagg;

CREATE TABLE roles (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(32) NOT NULL,
    UNIQUE KEY uq_roles_name (name)
);

CREATE TABLE users (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(254) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    roles_id BIGINT UNSIGNED NOT NULL,
    UNIQUE KEY uq_users_email (email),
    CONSTRAINT fk_users_roles
        FOREIGN KEY (roles_id) REFERENCES roles (id)
        ON DELETE RESTRICT
);

CREATE TABLE location (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    country VARCHAR(120) NOT NULL,
    city VARCHAR(120) NULL,
    region VARCHAR(120) NULL
);

CREATE TABLE profiles (
    user_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
    name VARCHAR(120) NULL,
    location_id BIGINT UNSIGNED NULL,
    format_work VARCHAR(32) NULL,
    desired_position VARCHAR(255) NULL,
    keywords VARCHAR(500) NULL,
    notification BOOLEAN NOT NULL DEFAULT FALSE,
    created_profile DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    description TEXT NULL,
    CONSTRAINT fk_profiles_users
        FOREIGN KEY (user_id) REFERENCES users (id)
        ON DELETE CASCADE,
    CONSTRAINT fk_profiles_location
        FOREIGN KEY (location_id) REFERENCES location (id)
        ON DELETE SET NULL
);

CREATE TABLE skills (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    slug VARCHAR(150) NOT NULL,
    UNIQUE KEY uq_skills_name (name),
    UNIQUE KEY uq_skills_slug (slug)
);

CREATE TABLE profile_skills (
    profile_id BIGINT UNSIGNED NOT NULL,
    skills_id BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (profile_id, skills_id),
    CONSTRAINT fk_profile_skills_profiles
        FOREIGN KEY (profile_id) REFERENCES profiles (user_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_profile_skills_skills
        FOREIGN KEY (skills_id) REFERENCES skills (id)
        ON DELETE RESTRICT
);

CREATE TABLE company (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL
);

CREATE TABLE parsable_job (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    url VARCHAR(1000) NOT NULL,
    status VARCHAR(24) NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    config JSON NULL,
    last_parsed DATETIME NULL,
    created DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE vacancies (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    location_id BIGINT UNSIGNED NULL,
    company_id BIGINT UNSIGNED NULL,
    parsable_job_id BIGINT UNSIGNED NULL,
    salary_min DECIMAL(12,2) NULL,
    salary_max DECIMAL(12,2) NULL,
    salary_currency CHAR(3) NULL,
    work_format VARCHAR(32) NULL,
    employment_type VARCHAR(32) NULL,
    experience VARCHAR(32) NULL,
    description TEXT NULL,
    requirements TEXT NULL,
    contacts JSON NULL,
    fingerprint CHAR(64) NULL,
    status VARCHAR(24) NOT NULL,
    KEY ix_vacancies_fingerprint (fingerprint),
    CONSTRAINT fk_vacancies_location
        FOREIGN KEY (location_id) REFERENCES location (id)
        ON DELETE SET NULL,
    CONSTRAINT fk_vacancies_company
        FOREIGN KEY (company_id) REFERENCES company (id)
        ON DELETE SET NULL,
    CONSTRAINT fk_vacancies_parsable_job
        FOREIGN KEY (parsable_job_id) REFERENCES parsable_job (id)
        ON DELETE RESTRICT
);

CREATE TABLE vacancy_skills (
    vacancy_id BIGINT UNSIGNED NOT NULL,
    skills_id BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (vacancy_id, skills_id),
    CONSTRAINT fk_vacancy_skills_vacancies
        FOREIGN KEY (vacancy_id) REFERENCES vacancies (id)
        ON DELETE CASCADE,
    CONSTRAINT fk_vacancy_skills_skills
        FOREIGN KEY (skills_id) REFERENCES skills (id)
        ON DELETE RESTRICT
);

CREATE TABLE favorites (
    user_id BIGINT UNSIGNED NOT NULL,
    vacancy_id BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (user_id, vacancy_id),
    CONSTRAINT fk_favorites_users
        FOREIGN KEY (user_id) REFERENCES users (id)
        ON DELETE CASCADE,
    CONSTRAINT fk_favorites_vacancies
        FOREIGN KEY (vacancy_id) REFERENCES vacancies (id)
        ON DELETE CASCADE
);

CREATE TABLE search_history (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    query_text VARCHAR(500) NULL,
    filters JSON NOT NULL,
    sort_by VARCHAR(24) NOT NULL,
    CONSTRAINT fk_search_history_users
        FOREIGN KEY (user_id) REFERENCES users (id)
        ON DELETE CASCADE
);

CREATE TABLE moderation_log (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NULL,
    object_id BIGINT UNSIGNED NOT NULL,
    object_type VARCHAR(32) NOT NULL,
    action VARCHAR(32) NOT NULL,
    KEY ix_moderation_log_object (object_type, object_id),
    CONSTRAINT fk_moderation_log_users
        FOREIGN KEY (user_id) REFERENCES users (id)
        ON DELETE SET NULL
);
CREATE TABLE collection_runs (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    source_id BIGINT UNSIGNED NOT NULL,
    started_at DATETIME NOT NULL,
    status VARCHAR(24) NOT NULL,
    created INT NOT NULL,
    updated INT NOT NULL,
    skipped INT NOT NULL,
    message VARCHAR(500) NOT NULL,
    FOREIGN KEY (source_id) REFERENCES parsable_job(id)
);
