IF DB_ID('LoanOps') IS NULL BEGIN CREATE DATABASE LoanOps;
END
GO USE LoanOps;
GO IF OBJECT_ID('dbo.StoreRlsPolicy', 'SP') IS NOT NULL BEGIN DROP SECURITY POLICY dbo.StoreRlsPolicy;
END
GO IF OBJECT_ID('dbo.fn_store_rls', 'IF') IS NOT NULL BEGIN DROP FUNCTION dbo.fn_store_rls;
END
GO IF OBJECT_ID('dbo.LoginStoreMap', 'U') IS NOT NULL DROP TABLE dbo.LoginStoreMap;
IF OBJECT_ID('dbo.Payments', 'U') IS NOT NULL DROP TABLE dbo.Payments;
IF OBJECT_ID('dbo.Loans', 'U') IS NOT NULL DROP TABLE dbo.Loans;
IF OBJECT_ID('dbo.Customers', 'U') IS NOT NULL DROP TABLE dbo.Customers;
IF OBJECT_ID('dbo.Stores', 'U') IS NOT NULL DROP TABLE dbo.Stores;
GO CREATE TABLE dbo.Stores (
		StoreId INT NOT NULL PRIMARY KEY,
		Name NVARCHAR(100) NOT NULL
	);
CREATE TABLE dbo.Customers (
	CustomerId INT IDENTITY(1, 1) NOT NULL PRIMARY KEY,
	StoreId INT NOT NULL,
	FullName NVARCHAR(150) NOT NULL,
	Document NVARCHAR(30) NOT NULL,
	CreatedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
	CONSTRAINT FK_Customers_Stores FOREIGN KEY (StoreId) REFERENCES dbo.Stores(StoreId)
);
CREATE TABLE dbo.Loans (
	LoanId INT IDENTITY(1, 1) NOT NULL PRIMARY KEY,
	StoreId INT NOT NULL,
	CustomerId INT NOT NULL,
	Principal DECIMAL(18, 2) NOT NULL,
	InterestRate DECIMAL(5, 2) NOT NULL,
	Status NVARCHAR(20) NOT NULL,
	CreatedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
	CONSTRAINT FK_Loans_Stores FOREIGN KEY (StoreId) REFERENCES dbo.Stores(StoreId),
	CONSTRAINT FK_Loans_Customers FOREIGN KEY (CustomerId) REFERENCES dbo.Customers(CustomerId)
);
CREATE TABLE dbo.Payments (
	PaymentId INT IDENTITY(1, 1) NOT NULL PRIMARY KEY,
	StoreId INT NOT NULL,
	LoanId INT NOT NULL,
	Amount DECIMAL(18, 2) NOT NULL,
	PaidAt DATETIME2 NOT NULL,
	CONSTRAINT FK_Payments_Stores FOREIGN KEY (StoreId) REFERENCES dbo.Stores(StoreId),
	CONSTRAINT FK_Payments_Loans FOREIGN KEY (LoanId) REFERENCES dbo.Loans(LoanId)
);
CREATE TABLE dbo.LoginStoreMap (
	LoginName SYSNAME NOT NULL,
	StoreId INT NOT NULL,
	RoleName SYSNAME NOT NULL,
	CONSTRAINT PK_LoginStoreMap PRIMARY KEY (LoginName, StoreId),
	CONSTRAINT FK_LoginStoreMap_Stores FOREIGN KEY (StoreId) REFERENCES dbo.Stores(StoreId)
);
GO
INSERT INTO dbo.Stores (StoreId, Name)
VALUES (1, 'Loja Central'),
	(2, 'Loja Norte');
INSERT INTO dbo.Customers (StoreId, FullName, Document, CreatedAt)
VALUES (
		1,
		'Maria Silva',
		'111.111.111-11',
		DATEADD(DAY, -40, SYSUTCDATETIME())
	),
	(
		1,
		'Joao Lima',
		'222.222.222-22',
		DATEADD(DAY, -20, SYSUTCDATETIME())
	),
	(
		2,
		'Ana Souza',
		'333.333.333-33',
		DATEADD(DAY, -25, SYSUTCDATETIME())
	),
	(
		2,
		'Pedro Costa',
		'444.444.444-44',
		DATEADD(DAY, -10, SYSUTCDATETIME())
	);
INSERT INTO dbo.Loans (
		StoreId,
		CustomerId,
		Principal,
		InterestRate,
		Status,
		CreatedAt
	)
VALUES (
		1,
		1,
		1200.00,
		4.50,
		'OPEN',
		DATEADD(DAY, -35, SYSUTCDATETIME())
	),
	(
		1,
		2,
		800.00,
		3.90,
		'OPEN',
		DATEADD(DAY, -15, SYSUTCDATETIME())
	),
	(
		2,
		3,
		950.00,
		4.10,
		'CLOSED',
		DATEADD(DAY, -22, SYSUTCDATETIME())
	),
	(
		2,
		4,
		1500.00,
		5.00,
		'OPEN',
		DATEADD(DAY, -8, SYSUTCDATETIME())
	);
INSERT INTO dbo.Payments (StoreId, LoanId, Amount, PaidAt)
VALUES (
		1,
		1,
		150.00,
		DATEADD(DAY, -20, SYSUTCDATETIME())
	),
	(1, 1, 200.00, DATEADD(DAY, -5, SYSUTCDATETIME())),
	(
		2,
		3,
		950.00,
		DATEADD(DAY, -12, SYSUTCDATETIME())
	);
GO CREATE
	OR ALTER FUNCTION dbo.fn_store_rls(@StoreId INT) RETURNS TABLE WITH SCHEMABINDING AS RETURN
SELECT 1 AS fn_access
WHERE EXISTS (
		SELECT 1
		FROM dbo.LoginStoreMap AS m
		WHERE m.LoginName = SUSER_SNAME()
			AND m.StoreId = @StoreId
	);
GO CREATE SECURITY POLICY dbo.StoreRlsPolicy
ADD FILTER PREDICATE dbo.fn_store_rls(StoreId) ON dbo.Stores,
	ADD FILTER PREDICATE dbo.fn_store_rls(StoreId) ON dbo.Customers,
	ADD FILTER PREDICATE dbo.fn_store_rls(StoreId) ON dbo.Loans,
	ADD FILTER PREDICATE dbo.fn_store_rls(StoreId) ON dbo.Payments WITH (STATE = ON);
GO CREATE
	OR ALTER PROCEDURE dbo.sp_WhoAmI AS BEGIN
SET NOCOUNT ON;
SELECT TOP 1 StoreId,
	RoleName
FROM dbo.LoginStoreMap
WHERE LoginName = SUSER_SNAME();
END
GO CREATE
	OR ALTER PROCEDURE dbo.sp_LoansByPeriod_Clerk @StartDate DATE,
	@EndDate DATE,
	@Offset INT,
	@Limit INT AS BEGIN
SET NOCOUNT ON;
SELECT LoanId,
	CustomerId,
	Principal,
	InterestRate,
	Status,
	CreatedAt
FROM dbo.Loans
WHERE CreatedAt >= @StartDate
	AND CreatedAt < DATEADD(DAY, 1, @EndDate)
ORDER BY CreatedAt DESC OFFSET @Offset ROWS FETCH NEXT @Limit ROWS ONLY;
END
GO CREATE
	OR ALTER PROCEDURE dbo.sp_LoansByPeriod_Manager @StartDate DATE,
	@EndDate DATE,
	@Offset INT,
	@Limit INT AS BEGIN
SET NOCOUNT ON;
SELECT l.LoanId,
	c.FullName,
	c.Document,
	l.Principal,
	l.InterestRate,
	l.Status,
	l.CreatedAt
FROM dbo.Loans AS l
	INNER JOIN dbo.Customers AS c ON c.CustomerId = l.CustomerId
WHERE l.CreatedAt >= @StartDate
	AND l.CreatedAt < DATEADD(DAY, 1, @EndDate)
ORDER BY l.CreatedAt DESC OFFSET @Offset ROWS FETCH NEXT @Limit ROWS ONLY;
END
GO CREATE
	OR ALTER PROCEDURE dbo.sp_OpenLoans_Clerk @Offset INT,
	@Limit INT AS BEGIN
SET NOCOUNT ON;
SELECT LoanId,
	CustomerId,
	Principal,
	InterestRate,
	Status,
	CreatedAt
FROM dbo.Loans
WHERE Status = 'OPEN'
ORDER BY CreatedAt DESC OFFSET @Offset ROWS FETCH NEXT @Limit ROWS ONLY;
END
GO CREATE
	OR ALTER PROCEDURE dbo.sp_OpenLoans_Manager @Offset INT,
	@Limit INT AS BEGIN
SET NOCOUNT ON;
SELECT l.LoanId,
	c.FullName,
	c.Document,
	l.Principal,
	l.InterestRate,
	l.Status,
	l.CreatedAt
FROM dbo.Loans AS l
	INNER JOIN dbo.Customers AS c ON c.CustomerId = l.CustomerId
WHERE l.Status = 'OPEN'
ORDER BY l.CreatedAt DESC OFFSET @Offset ROWS FETCH NEXT @Limit ROWS ONLY;
END
GO CREATE
	OR ALTER PROCEDURE dbo.sp_PaymentsByPeriod_Clerk @StartDate DATE,
	@EndDate DATE,
	@Offset INT,
	@Limit INT AS BEGIN
SET NOCOUNT ON;
SELECT PaymentId,
	LoanId,
	Amount,
	PaidAt
FROM dbo.Payments
WHERE PaidAt >= @StartDate
	AND PaidAt < DATEADD(DAY, 1, @EndDate)
ORDER BY PaidAt DESC OFFSET @Offset ROWS FETCH NEXT @Limit ROWS ONLY;
END
GO CREATE
	OR ALTER PROCEDURE dbo.sp_PaymentsByPeriod_Manager @StartDate DATE,
	@EndDate DATE,
	@Offset INT,
	@Limit INT AS BEGIN
SET NOCOUNT ON;
SELECT p.PaymentId,
	l.LoanId,
	c.FullName,
	c.Document,
	p.Amount,
	p.PaidAt
FROM dbo.Payments AS p
	INNER JOIN dbo.Loans AS l ON l.LoanId = p.LoanId
	INNER JOIN dbo.Customers AS c ON c.CustomerId = l.CustomerId
WHERE p.PaidAt >= @StartDate
	AND p.PaidAt < DATEADD(DAY, 1, @EndDate)
ORDER BY p.PaidAt DESC OFFSET @Offset ROWS FETCH NEXT @Limit ROWS ONLY;
END
GO CREATE
	OR ALTER PROCEDURE dbo.sp_Delinquency @DaysNoPayment INT,
	@Offset INT,
	@Limit INT AS BEGIN
SET NOCOUNT ON;
WITH LastPay AS (
	SELECT LoanId,
		MAX(PaidAt) AS LastPaidAt
	FROM dbo.Payments
	GROUP BY LoanId
)
SELECT l.LoanId,
	l.Principal,
	l.Status,
	lp.LastPaidAt
FROM dbo.Loans AS l
	LEFT JOIN LastPay AS lp ON lp.LoanId = l.LoanId
WHERE l.Status = 'OPEN'
	AND (
		lp.LastPaidAt IS NULL
		OR lp.LastPaidAt < DATEADD(DAY, - @DaysNoPayment, SYSUTCDATETIME())
	)
ORDER BY l.CreatedAt DESC OFFSET @Offset ROWS FETCH NEXT @Limit ROWS ONLY;
END
GO CREATE
	OR ALTER PROCEDURE dbo.sp_Delinquency_Manager @DaysNoPayment INT,
	@Offset INT,
	@Limit INT AS BEGIN
SET NOCOUNT ON;
WITH LastPay AS (
	SELECT LoanId,
		MAX(PaidAt) AS LastPaidAt
	FROM dbo.Payments
	GROUP BY LoanId
)
SELECT l.LoanId,
	c.FullName,
	c.Document,
	l.Principal,
	l.Status,
	lp.LastPaidAt
FROM dbo.Loans AS l
	INNER JOIN dbo.Customers AS c ON c.CustomerId = l.CustomerId
	LEFT JOIN LastPay AS lp ON lp.LoanId = l.LoanId
WHERE l.Status = 'OPEN'
	AND (
		lp.LastPaidAt IS NULL
		OR lp.LastPaidAt < DATEADD(DAY, - @DaysNoPayment, SYSUTCDATETIME())
	)
ORDER BY l.CreatedAt DESC OFFSET @Offset ROWS FETCH NEXT @Limit ROWS ONLY;
END
GO CREATE
	OR ALTER PROCEDURE dbo.sp_Delinquency_Aggregated @DaysNoPayment INT AS BEGIN
SET NOCOUNT ON;
WITH LastPay AS (
	SELECT LoanId,
		MAX(PaidAt) AS LastPaidAt
	FROM dbo.Payments
	GROUP BY LoanId
)
SELECT COUNT(*) AS TotalDelinquentLoans,
	SUM(l.Principal) AS TotalPrincipal,
	DATEADD(DAY, - @DaysNoPayment, SYSUTCDATETIME()) AS CutoffDate
FROM dbo.Loans AS l
	LEFT JOIN LastPay AS lp ON lp.LoanId = l.LoanId
WHERE l.Status = 'OPEN'
	AND (
		lp.LastPaidAt IS NULL
		OR lp.LastPaidAt < DATEADD(DAY, - @DaysNoPayment, SYSUTCDATETIME())
	);
END
GO CREATE
	OR ALTER PROCEDURE dbo.sp_CustomerByDocument_Manager @Document NVARCHAR(30),
	@Offset INT,
	@Limit INT AS BEGIN
SET NOCOUNT ON;
SELECT c.CustomerId,
	c.FullName,
	c.Document,
	c.CreatedAt
FROM dbo.Customers AS c
WHERE c.Document = @Document
ORDER BY c.CreatedAt DESC OFFSET @Offset ROWS FETCH NEXT @Limit ROWS ONLY;
END
GO CREATE
	OR ALTER PROCEDURE dbo.sp_DailySummary @Date DATE AS BEGIN
SET NOCOUNT ON;
SELECT COUNT(DISTINCT l.LoanId) AS LoansCount,
	SUM(l.Principal) AS TotalPrincipal,
	(
		SELECT SUM(p.Amount)
		FROM dbo.Payments AS p
		WHERE CAST(p.PaidAt AS DATE) = @Date
	) AS TotalPayments
FROM dbo.Loans AS l
WHERE CAST(l.CreatedAt AS DATE) = @Date;
END
GO IF NOT EXISTS (
		SELECT 1
		FROM sys.database_principals
		WHERE name = 'role_store_clerk'
	) BEGIN CREATE ROLE role_store_clerk;
END IF NOT EXISTS (
	SELECT 1
	FROM sys.database_principals
	WHERE name = 'role_store_manager'
) BEGIN CREATE ROLE role_store_manager;
END IF NOT EXISTS (
	SELECT 1
	FROM sys.database_principals
	WHERE name = 'role_auditor'
) BEGIN CREATE ROLE role_auditor;
END
GO DENY
SELECT ON dbo.Stores TO role_store_clerk;
DENY
SELECT ON dbo.Customers TO role_store_clerk;
DENY
SELECT ON dbo.Loans TO role_store_clerk;
DENY
SELECT ON dbo.Payments TO role_store_clerk;
DENY
SELECT ON dbo.LoginStoreMap TO role_store_clerk;
DENY
SELECT ON dbo.Stores TO role_store_manager;
DENY
SELECT ON dbo.Customers TO role_store_manager;
DENY
SELECT ON dbo.Loans TO role_store_manager;
DENY
SELECT ON dbo.Payments TO role_store_manager;
DENY
SELECT ON dbo.LoginStoreMap TO role_store_manager;
DENY
SELECT ON dbo.Stores TO role_auditor;
DENY
SELECT ON dbo.Customers TO role_auditor;
DENY
SELECT ON dbo.Loans TO role_auditor;
DENY
SELECT ON dbo.Payments TO role_auditor;
DENY
SELECT ON dbo.LoginStoreMap TO role_auditor;
GO
GRANT EXECUTE ON dbo.sp_WhoAmI TO role_store_clerk;
GRANT EXECUTE ON dbo.sp_LoansByPeriod_Clerk TO role_store_clerk;
GRANT EXECUTE ON dbo.sp_OpenLoans_Clerk TO role_store_clerk;
GRANT EXECUTE ON dbo.sp_PaymentsByPeriod_Clerk TO role_store_clerk;
GRANT EXECUTE ON dbo.sp_Delinquency TO role_store_clerk;
GRANT EXECUTE ON dbo.sp_DailySummary TO role_store_clerk;
GRANT EXECUTE ON dbo.sp_WhoAmI TO role_store_manager;
GRANT EXECUTE ON dbo.sp_LoansByPeriod_Manager TO role_store_manager;
GRANT EXECUTE ON dbo.sp_OpenLoans_Manager TO role_store_manager;
GRANT EXECUTE ON dbo.sp_PaymentsByPeriod_Manager TO role_store_manager;
GRANT EXECUTE ON dbo.sp_Delinquency_Manager TO role_store_manager;
GRANT EXECUTE ON dbo.sp_CustomerByDocument_Manager TO role_store_manager;
GRANT EXECUTE ON dbo.sp_DailySummary TO role_store_manager;
GRANT EXECUTE ON dbo.sp_WhoAmI TO role_auditor;
GRANT EXECUTE ON dbo.sp_Delinquency_Aggregated TO role_auditor;
GRANT EXECUTE ON dbo.sp_DailySummary TO role_auditor;
GO IF NOT EXISTS (
		SELECT 1
		FROM sys.server_principals
		WHERE name = 'loan_store1_clerk'
	) BEGIN CREATE LOGIN loan_store1_clerk WITH PASSWORD = 'ChangeMe!123';
END IF NOT EXISTS (
	SELECT 1
	FROM sys.server_principals
	WHERE name = 'loan_store1_manager'
) BEGIN CREATE LOGIN loan_store1_manager WITH PASSWORD = 'ChangeMe!123';
END IF NOT EXISTS (
	SELECT 1
	FROM sys.server_principals
	WHERE name = 'loan_store2_clerk'
) BEGIN CREATE LOGIN loan_store2_clerk WITH PASSWORD = 'ChangeMe!123';
END IF NOT EXISTS (
	SELECT 1
	FROM sys.server_principals
	WHERE name = 'loan_store2_manager'
) BEGIN CREATE LOGIN loan_store2_manager WITH PASSWORD = 'ChangeMe!123';
END IF NOT EXISTS (
	SELECT 1
	FROM sys.server_principals
	WHERE name = 'loan_store1_auditor'
) BEGIN CREATE LOGIN loan_store1_auditor WITH PASSWORD = 'ChangeMe!123';
END IF NOT EXISTS (
	SELECT 1
	FROM sys.server_principals
	WHERE name = 'loan_test_clerk'
) BEGIN CREATE LOGIN loan_test_clerk WITH PASSWORD = 'ChangeMe!123';
END
GO IF NOT EXISTS (
		SELECT 1
		FROM sys.database_principals
		WHERE name = 'loan_store1_clerk'
	) BEGIN CREATE USER loan_store1_clerk FOR LOGIN loan_store1_clerk;
END IF NOT EXISTS (
	SELECT 1
	FROM sys.database_principals
	WHERE name = 'loan_store1_manager'
) BEGIN CREATE USER loan_store1_manager FOR LOGIN loan_store1_manager;
END IF NOT EXISTS (
	SELECT 1
	FROM sys.database_principals
	WHERE name = 'loan_store2_clerk'
) BEGIN CREATE USER loan_store2_clerk FOR LOGIN loan_store2_clerk;
END IF NOT EXISTS (
	SELECT 1
	FROM sys.database_principals
	WHERE name = 'loan_store2_manager'
) BEGIN CREATE USER loan_store2_manager FOR LOGIN loan_store2_manager;
END IF NOT EXISTS (
	SELECT 1
	FROM sys.database_principals
	WHERE name = 'loan_store1_auditor'
) BEGIN CREATE USER loan_store1_auditor FOR LOGIN loan_store1_auditor;
END IF NOT EXISTS (
	SELECT 1
	FROM sys.database_principals
	WHERE name = 'loan_test_clerk'
) BEGIN CREATE USER loan_test_clerk FOR LOGIN loan_test_clerk;
END
GO EXEC sp_addrolemember 'role_store_clerk',
	'loan_store1_clerk';
EXEC sp_addrolemember 'role_store_manager',
'loan_store1_manager';
EXEC sp_addrolemember 'role_store_clerk',
'loan_store2_clerk';
EXEC sp_addrolemember 'role_store_manager',
'loan_store2_manager';
EXEC sp_addrolemember 'role_auditor',
'loan_store1_auditor';
EXEC sp_addrolemember 'role_store_clerk',
'loan_test_clerk';
GO
DELETE FROM dbo.LoginStoreMap;
INSERT INTO dbo.LoginStoreMap (LoginName, StoreId, RoleName)
VALUES ('loan_store1_clerk', 1, 'role_store_clerk'),
	('loan_store1_manager', 1, 'role_store_manager'),
	('loan_store2_clerk', 2, 'role_store_clerk'),
	('loan_store2_manager', 2, 'role_store_manager'),
	('loan_store1_auditor', 1, 'role_auditor'),
	('loan_test_clerk', 1, 'role_store_clerk');
GO