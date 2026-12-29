-- The MCP server's own database login. It can read the known issues, and read and write the index of
-- the clients' code, and nothing else, so no tool can ever reach the messages. Run by `make up`; safe
-- to run again.
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'support_tools') THEN
    CREATE ROLE support_tools LOGIN PASSWORD 'support-tools-local';
  END IF;
END $$;
GRANT SELECT ON known_issues TO support_tools;
GRANT SELECT, INSERT, DELETE ON code_chunks TO support_tools;
