/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string
  readonly VITE_SUPABASE_URL?: string
  readonly VITE_SUPABASE_ANON_KEY?: string
  readonly VITE_MAP_STYLE_URL?: string
  readonly VITE_DEV_AUTH?: string
  readonly VITE_ROUTER_MODE?: 'browser' | 'hash'
}
