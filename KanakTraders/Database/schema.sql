-- Kanak Traders Phase 1 MySQL Schema
-- Note: No Hindi-related columns are included.

CREATE DATABASE IF NOT EXISTS kanak_traders
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE kanak_traders;

CREATE TABLE IF NOT EXISTS items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    item_code VARCHAR(32) NOT NULL UNIQUE,
    item_name VARCHAR(150) NOT NULL,
    unit VARCHAR(32) NOT NULL DEFAULT 'PCS',
    sale_rate DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    purchase_rate DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    opening_stock DECIMAL(12, 3) NOT NULL DEFAULT 0.000,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_items_name (item_name),
    INDEX idx_items_code (item_code)
);

CREATE TABLE IF NOT EXISTS parties (
    id INT AUTO_INCREMENT PRIMARY KEY,
    party_code VARCHAR(32) NOT NULL UNIQUE,
    party_name VARCHAR(150) NOT NULL,
    address VARCHAR(255) DEFAULT '',
    city_state VARCHAR(120) DEFAULT '',
    mobile VARCHAR(20) DEFAULT '',
    gstin VARCHAR(20) DEFAULT '',
    opening_balance DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    party_type VARCHAR(32) NOT NULL DEFAULT 'Customer',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_parties_name (party_name),
    INDEX idx_parties_code (party_code)
);

CREATE TABLE IF NOT EXISTS sales (
    id INT AUTO_INCREMENT PRIMARY KEY,
    bill_no VARCHAR(32) NOT NULL UNIQUE,
    bill_date DATE NOT NULL,
    party_id INT NOT NULL,
    party_name VARCHAR(150) NOT NULL,
    party_address VARCHAR(255) DEFAULT '',
    party_mobile VARCHAR(20) DEFAULT '',
    party_gstin VARCHAR(20) DEFAULT '',
    payment_mode VARCHAR(32) NOT NULL DEFAULT 'Cash',
    remarks VARCHAR(255) DEFAULT '',
    total_qty DECIMAL(12, 3) NOT NULL DEFAULT 0.000,
    sub_total DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    discount_amount DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    other_charges DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    net_total DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_sales_party FOREIGN KEY (party_id) REFERENCES parties(id) ON DELETE RESTRICT,
    INDEX idx_sales_bill_no (bill_no),
    INDEX idx_sales_date (bill_date)
);

CREATE TABLE IF NOT EXISTS sale_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sale_id INT NOT NULL,
    s_no INT NOT NULL,
    item_id INT NOT NULL,
    item_name VARCHAR(150) NOT NULL,
    unit VARCHAR(32) NOT NULL DEFAULT 'PCS',
    qty DECIMAL(12, 3) NOT NULL DEFAULT 0.000,
    rate DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    amount DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    CONSTRAINT fk_sale_items_sale FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE,
    CONSTRAINT fk_sale_items_item FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE RESTRICT
);
