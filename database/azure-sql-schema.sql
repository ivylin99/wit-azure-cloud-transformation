-- WIT Student Registration: Azure SQL Database schema (T-SQL)
-- DRAFT (Phase 1). Not yet executed against any Azure resource.
-- Must match registration-app/models.py.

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
