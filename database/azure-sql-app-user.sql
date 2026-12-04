-- WIT Student Registration: database access for the registration web app (T-SQL)
--
-- Step 2 of 2. Run ONCE, after azure-sql-schema.sql, connected to the registration
-- database (not master) as the server's Microsoft Entra administrator, after the
-- web app's system-assigned managed identity has been enabled.
--
-- Not yet executed against any Azure resource.
--
-- Replace <registration-web-app-name> with the web app's name (the managed
-- identity's display name), e.g. the proposed app-wit-registration-ll26.
--
-- Least privilege: the registration workflow only inserts registrations and reads
-- them back (confirmation page, duplicate check, readiness SELECT 1). The app's
-- identity therefore gets SELECT and INSERT on this one table: no UPDATE, DELETE,
-- DDL, db_owner, db_datawriter (which would include UPDATE and DELETE on every
-- table) or server-level permissions. Schema changes stay with the administrator.

-- Contained database user for the managed identity (no password)
CREATE USER [<registration-web-app-name>] FROM EXTERNAL PROVIDER;

GRANT SELECT, INSERT ON OBJECT::dbo.registrations TO [<registration-web-app-name>];

-- Verification (read-only): the user and its permissions
SELECT pr.name AS principal, pr.type_desc, pe.permission_name, pe.state_desc,
       OBJECT_NAME(pe.major_id) AS object_name
FROM sys.database_principals AS pr
LEFT JOIN sys.database_permissions AS pe ON pe.grantee_principal_id = pr.principal_id
WHERE pr.name = N'<registration-web-app-name>';

-- If the managed identity is ever disabled and enabled again, it gets a new
-- identity: drop and re-create the user, then grant again.
--   DROP USER [<registration-web-app-name>];
