-- ==============================================================================
-- Sortify v3.0.0 — Cloud Storage, Razorpay & Authentication PostgreSQL Schema
-- ==============================================================================
-- Run this migration in your Supabase SQL Editor.
-- Configures user profiles, cloud files, payments, storage entitlements, and RLS policies.
-- ==============================================================================

-- 1. Enable UUID extension if not already available
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ------------------------------------------------------------------------------
-- Table 1: profiles (Application User Profiles)
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    display_name TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT TIMEZONE('utc', NOW()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT TIMEZONE('utc', NOW())
);

-- Index for fast user lookups
CREATE INDEX IF NOT EXISTS idx_profiles_email ON public.profiles(email);

-- ------------------------------------------------------------------------------
-- Table 2: cloud_files (Temporary Cloud File Metadata)
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.cloud_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    original_name TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    file_size BIGINT NOT NULL DEFAULT 0,
    mime_type TEXT NOT NULL DEFAULT 'application/octet-stream',
    is_zip BOOLEAN NOT NULL DEFAULT FALSE,
    file_count INTEGER NOT NULL DEFAULT 1,
    folder_name TEXT,
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT TIMEZONE('utc', NOW()),
    expires_at TIMESTAMPTZ NOT NULL,
    deleted_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('UPLOADING', 'ACTIVE', 'EXPIRING_SOON', 'EXPIRED', 'DELETING', 'DELETED', 'FAILED')),
    sha256 TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT TIMEZONE('utc', NOW()),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT TIMEZONE('utc', NOW())
);

-- Indexes for querying by user, status, and expiration
CREATE INDEX IF NOT EXISTS idx_cloud_files_user_status ON public.cloud_files(user_id, status);
CREATE INDEX IF NOT EXISTS idx_cloud_files_expires_at ON public.cloud_files(expires_at) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS idx_cloud_files_storage_path ON public.cloud_files(storage_path);

-- ------------------------------------------------------------------------------
-- Table 3: payments (Razorpay Payment Transactions)
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.payments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    cloud_file_id UUID REFERENCES public.cloud_files(id) ON DELETE SET NULL,
    plan_id TEXT,
    razorpay_order_id TEXT NOT NULL,
    razorpay_payment_id TEXT,
    razorpay_signature TEXT,
    amount NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    currency TEXT NOT NULL DEFAULT 'INR',
    status TEXT NOT NULL DEFAULT 'CREATED' CHECK (status IN ('CREATED', 'PENDING', 'PAID', 'VERIFIED', 'FAILED', 'REFUNDED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT TIMEZONE('utc', NOW()),
    paid_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_payments_user_order ON public.payments(user_id, razorpay_order_id);
CREATE INDEX IF NOT EXISTS idx_payments_status ON public.payments(status);

-- ------------------------------------------------------------------------------
-- Table 4: storage_entitlements (Billing, Tiered Capacities & Retention Entitlements)
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.storage_entitlements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    cloud_file_id UUID REFERENCES public.cloud_files(id) ON DELETE SET NULL,
    payment_id TEXT,
    plan_id TEXT NOT NULL DEFAULT '1gb',
    capacity_bytes BIGINT NOT NULL DEFAULT 1073741824,
    amount_paid NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    currency TEXT NOT NULL DEFAULT 'INR',
    storage_days INTEGER NOT NULL DEFAULT 30,
    started_at TIMESTAMPTZ NOT NULL DEFAULT TIMEZONE('utc', NOW()),
    expires_at TIMESTAMPTZ NOT NULL,
    max_days INTEGER NOT NULL DEFAULT 30,
    status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('PENDING', 'PAID', 'ACTIVE', 'EXTENDED', 'EXPIRED', 'FAILED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT TIMEZONE('utc', NOW())
);

CREATE INDEX IF NOT EXISTS idx_entitlements_user_file ON public.storage_entitlements(user_id, cloud_file_id);
CREATE INDEX IF NOT EXISTS idx_entitlements_status ON public.storage_entitlements(status);

-- ------------------------------------------------------------------------------
-- Automatic Profile Creation Trigger on Auth Signup
-- ------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.profiles (id, email, display_name)
    VALUES (
        NEW.id,
        NEW.email,
        COALESCE(NEW.raw_user_meta_data->>'display_name', SPLIT_PART(NEW.email, '@', 1))
    )
    ON CONFLICT (id) DO UPDATE
    SET email = EXCLUDED.email,
        updated_at = TIMEZONE('utc', NOW());
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- ------------------------------------------------------------------------------
-- ROW LEVEL SECURITY (RLS) POLICIES
-- ------------------------------------------------------------------------------

-- Enable RLS on all public tables
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cloud_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.storage_entitlements ENABLE ROW LEVEL SECURITY;

-- 1. Profiles Policies
CREATE POLICY "Users can view their own profile"
    ON public.profiles FOR SELECT
    USING (auth.uid() = id);

CREATE POLICY "Users can update their own profile"
    ON public.profiles FOR UPDATE
    USING (auth.uid() = id);

-- 2. Cloud Files Policies
CREATE POLICY "Users can select their own active cloud files"
    ON public.cloud_files FOR SELECT
    USING (auth.uid() = user_id AND deleted_at IS NULL);

CREATE POLICY "Users can insert their own cloud files"
    ON public.cloud_files FOR INSERT
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update their own cloud files"
    ON public.cloud_files FOR UPDATE
    USING (auth.uid() = user_id);

CREATE POLICY "Users can delete their own cloud files"
    ON public.cloud_files FOR DELETE
    USING (auth.uid() = user_id);

-- 3. Payments Policies
CREATE POLICY "Users can view their own payments"
    ON public.payments FOR SELECT
    USING (auth.uid() = user_id);

CREATE POLICY "Users can insert their own payments"
    ON public.payments FOR INSERT
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update their own payments"
    ON public.payments FOR UPDATE
    USING (auth.uid() = user_id);

-- 4. Storage Entitlements Policies
CREATE POLICY "Users can view their own entitlements"
    ON public.storage_entitlements FOR SELECT
    USING (auth.uid() = user_id);

CREATE POLICY "Users can insert their own entitlements"
    ON public.storage_entitlements FOR INSERT
    WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update their own entitlements"
    ON public.storage_entitlements FOR UPDATE
    USING (auth.uid() = user_id);

-- ------------------------------------------------------------------------------
-- SUPABASE STORAGE BUCKET & ACCESS POLICIES
-- ------------------------------------------------------------------------------
-- Create the private storage bucket if it does not exist (50 GB limit)
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES ('sortify-files', 'sortify-files', false, 53687091200, NULL)
ON CONFLICT (id) DO UPDATE
SET public = false,
    file_size_limit = 53687091200;

-- Storage Policy: Users can view/download their own files
CREATE POLICY "Users can view their own storage objects"
    ON storage.objects FOR SELECT
    USING (
        bucket_id = 'sortify-files'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

-- Storage Policy: Users can upload to their own user-isolated directory
CREATE POLICY "Users can upload objects to their own folder"
    ON storage.objects FOR INSERT
    WITH CHECK (
        bucket_id = 'sortify-files'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

-- Storage Policy: Users can update their own objects
CREATE POLICY "Users can update their own storage objects"
    ON storage.objects FOR UPDATE
    USING (
        bucket_id = 'sortify-files'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

-- Storage Policy: Users can delete their own storage objects
CREATE POLICY "Users can delete their own storage objects"
    ON storage.objects FOR DELETE
    USING (
        bucket_id = 'sortify-files'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );
