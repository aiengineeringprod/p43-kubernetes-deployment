-- Generated from app/db.py (SQLAlchemy models) for PostgreSQL 16. The API also creates these tables at start-up.
-- Optional: the API runs the same DDL at start-up. Use this file for a Kubernetes Job or psql on an empty database.

CREATE TABLE audit_events (
	id SERIAL NOT NULL, 
	tenant_id VARCHAR(64) NOT NULL, 
	actor_hash VARCHAR(16) NOT NULL, 
	action VARCHAR(64) NOT NULL, 
	resource VARCHAR(128) NOT NULL, 
	policy_version VARCHAR(32) NOT NULL, 
	outcome VARCHAR(16) NOT NULL, 
	request_id VARCHAR(64) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_audit_events_tenant_id ON audit_events (tenant_id);

CREATE TABLE deployment_plans (
	id VARCHAR(36) NOT NULL, 
	tenant_id VARCHAR(64) NOT NULL, 
	caller VARCHAR(64) NOT NULL, 
	purpose VARCHAR(200) NOT NULL, 
	correlation_id VARCHAR(64) NOT NULL, 
	service VARCHAR(64) NOT NULL, 
	namespace VARCHAR(64) NOT NULL, 
	replicas INTEGER NOT NULL, 
	spec_json JSON NOT NULL, 
	decision VARCHAR(8) NOT NULL, 
	violations_json JSON NOT NULL, 
	policy_version VARCHAR(32) NOT NULL, 
	request_id VARCHAR(64) NOT NULL, 
	idempotency_key VARCHAR(128), 
	request_hash VARCHAR(64), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_plans_tenant_idem UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX ix_deployment_plans_tenant_id ON deployment_plans (tenant_id);

CREATE TABLE rollout_attempts (
	id VARCHAR(36) NOT NULL, 
	tenant_id VARCHAR(64) NOT NULL, 
	plan_id VARCHAR(36) NOT NULL, 
	outcome VARCHAR(16) NOT NULL, 
	error_code VARCHAR(48), 
	scenario VARCHAR(32) NOT NULL, 
	read_attempts INTEGER NOT NULL, 
	wrote BOOLEAN NOT NULL, 
	deadline_ms INTEGER NOT NULL, 
	detail VARCHAR(240) NOT NULL, 
	request_id VARCHAR(64) NOT NULL, 
	idempotency_key VARCHAR(128), 
	request_hash VARCHAR(64), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_rollouts_tenant_idem UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX ix_rollout_attempts_tenant_id ON rollout_attempts (tenant_id);
CREATE INDEX ix_rollout_attempts_plan_id ON rollout_attempts (plan_id);

