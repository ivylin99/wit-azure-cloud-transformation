-- WIT Student Registration: Azure SQL Database schema (T-SQL)
-- Not yet executed against any Azure resource. In production the app does not create
-- tables (AUTO_CREATE_TABLES is off), so this script is applied once by an admin.
-- Columns, types and constraints must match registration-app/models.py (checked by
-- registration-app/tests/test_database.py at the DDL level, not on a live database).
-- NVARCHAR stores Unicode names; DATETIMEOFFSET stores the UTC timestamp.

IF OBJECT_ID(N'dbo.registrations', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.registrations (
        id          INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_registrations PRIMARY KEY,
        reference   NVARCHAR(20)  NOT NULL CONSTRAINT UQ_registrations_reference UNIQUE,
        first_name  NVARCHAR(100) NOT NULL,
        last_name   NVARCHAR(100) NOT NULL,
        email       NVARCHAR(254) NOT NULL,
        campus      NVARCHAR(50)  NOT NULL,
        school      NVARCHAR(50)  NOT NULL,
        program     NVARCHAR(100) NOT NULL,
        created_at  DATETIMEOFFSET NOT NULL
                    CONSTRAINT DF_registrations_created_at DEFAULT SYSDATETIMEOFFSET()
    );
END;
GO

-- Least-privilege access for the registration web app's managed identity
-- (run once by the Microsoft Entra admin of the SQL server, after deployment):
-- CREATE USER [app-wit-registration-ll26] FROM EXTERNAL PROVIDER;
-- ALTER ROLE db_datareader ADD MEMBER [app-wit-registration-ll26];
-- ALTER ROLE db_datawriter ADD MEMBER [app-wit-registration-ll26];
