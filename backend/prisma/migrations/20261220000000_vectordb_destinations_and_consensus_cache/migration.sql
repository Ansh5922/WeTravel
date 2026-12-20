-- AlterTable: Add origin and destination to trip_groups
ALTER TABLE "trip_groups"
  ADD COLUMN IF NOT EXISTS "origin" VARCHAR(150),
  ADD COLUMN IF NOT EXISTS "destination" VARCHAR(150);

-- AlterTable: Add preferred_start_time and cached_travel_data to group_consensus_profiles
ALTER TABLE "group_consensus_profiles"
  ADD COLUMN IF NOT EXISTS "preferred_start_time" VARCHAR(10) DEFAULT '08:00',
  ADD COLUMN IF NOT EXISTS "cached_travel_data" JSONB,
  ADD COLUMN IF NOT EXISTS "travel_data_updated_at" TIMESTAMPTZ;

-- AlterTable: Expand destinations_catalog with rich places metadata and pgvector search support
ALTER TABLE "destinations_catalog"
  ADD COLUMN IF NOT EXISTS "region" VARCHAR(50),
  ADD COLUMN IF NOT EXISTS "aliases" JSONB,
  ADD COLUMN IF NOT EXISTS "places" JSONB,
  ADD COLUMN IF NOT EXISTS "popular_for" TEXT,
  ADD COLUMN IF NOT EXISTS "best_season" VARCHAR(100);

CREATE INDEX IF NOT EXISTS "idx_destinations_catalog_name_lower"
  ON "destinations_catalog" (LOWER("name"));
