-- =============================================================================
-- DATABASE & SCHEMA INITIALIZATION SCRIPT
-- Target Database: no_exit_strategy_dw (Microsoft SQL Server)
-- =============================================================================
-- CAUTION: RUN ONCE DURING INITIAL ENVIRONMENT SETUP ONLY!
-- Executing this script tests whether the database and schemas pre-exist.
-- If the database exists, it will DROP and RECREATE it, resulting in 
-- PERMANENT LOSS of all tables and data.
-- Do NOT execute this script in production without prior backups!
-- =============================================================================

USE master;
GO

-- 1. Test whether database pre-exists, drop and recreate
IF DB_ID('no_exit_strategy_dw') IS NOT NULL
BEGIN
    PRINT 'Database [no_exit_strategy_dw] pre-exists. Terminating active connections and dropping...';
    ALTER DATABASE no_exit_strategy_dw SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE no_exit_strategy_dw;
    PRINT 'Database [no_exit_strategy_dw] dropped successfully.';
END
GO

PRINT 'Creating database [no_exit_strategy_dw]...';
CREATE DATABASE no_exit_strategy_dw;
GO

PRINT 'Switching context to [no_exit_strategy_dw]...';
USE no_exit_strategy_dw;
GO

-- 2. Create Medallion Architecture layer schemas
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'staging')
BEGIN
    EXEC('CREATE SCHEMA staging');
    PRINT 'Schema [staging] created.';
END
GO

IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'bronze')
BEGIN
    EXEC('CREATE SCHEMA bronze');
    PRINT 'Schema [bronze] created.';
END
GO

IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'silver')
BEGIN
    EXEC('CREATE SCHEMA silver');
    PRINT 'Schema [silver] created.';
END
GO

IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'gold')
BEGIN
    EXEC('CREATE SCHEMA gold');
    PRINT 'Schema [gold] created.';
END
GO

IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'gold_ml')
BEGIN
    EXEC('CREATE SCHEMA gold_ml');
    PRINT 'Schema [gold_ml] created.';
END
GO

IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'ops')
BEGIN
    EXEC('CREATE SCHEMA ops');
    PRINT 'Schema [ops] created.';
END
GO

PRINT 'Warehouse database and all layer schemas successfully initialized.';
GO
