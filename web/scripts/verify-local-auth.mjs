import { readFile } from 'node:fs/promises'
import { createClient } from '@supabase/supabase-js'

function parseEnv(contents) {
  return Object.fromEntries(
    contents
      .split(/\r?\n/)
      .filter((line) => line && !line.startsWith('#'))
      .map((line) => {
        const separator = line.indexOf('=')
        return [line.slice(0, separator), line.slice(separator + 1)]
      }),
  )
}

async function confirmationLinkFor(email) {
  const deadline = Date.now() + 10_000
  while (Date.now() < deadline) {
    const inbox = await fetch('http://127.0.0.1:54324/api/v1/messages').then((response) => response.json())
    const message = inbox.messages.find((item) =>
      item.To?.some((recipient) => recipient.Address.toLowerCase() === email.toLowerCase()),
    )
    if (message) {
      const contents = await fetch(`http://127.0.0.1:54324/api/v1/message/${message.ID}`).then((response) => response.json())
      const body = `${contents.HTML ?? ''}\n${contents.Text ?? ''}`
      const link = body.match(/https?:\/\/[^"'<>\s]+\/auth\/v1\/verify\?[^"'<>\s]+/)?.[0]
      if (link) return link.replaceAll('&amp;', '&')
    }
    await new Promise((resolve) => setTimeout(resolve, 250))
  }
  throw new Error(`No confirmation email arrived for ${email}`)
}

const env = parseEnv(await readFile(new URL('../.env.local', import.meta.url), 'utf8'))
const supabaseUrl = env.VITE_SUPABASE_URL
const publishableKey = env.VITE_SUPABASE_ANON_KEY
const apiUrl = env.VITE_API_URL

if (!supabaseUrl?.startsWith('http://127.0.0.1:54321')) {
  throw new Error('This check only runs against the local Supabase stack')
}

const email = `loopscout-auth-${Date.now()}@example.com`
const password = 'LoopScoutTest1'
const client = createClient(supabaseUrl, publishableKey, {
  auth: { persistSession: false, autoRefreshToken: false },
})

const { data: signUpData, error: signUpError } = await client.auth.signUp({
  email,
  password,
  options: {
    emailRedirectTo: 'http://127.0.0.1:5173/saved',
    data: { display_name: 'LoopScout Auth Check' },
  },
})
if (signUpError) throw signUpError

let emailConfirmed = Boolean(signUpData.session)
if (!emailConfirmed) {
  const confirmationLink = await confirmationLinkFor(email)
  const confirmation = await fetch(confirmationLink, { redirect: 'manual' })
  if (![302, 303].includes(confirmation.status)) {
    throw new Error(`Email confirmation failed with HTTP ${confirmation.status}`)
  }
  emailConfirmed = true
}

const { data: signInData, error: signInError } = await client.auth.signInWithPassword({
  email,
  password,
})
if (signInError || !signInData.session) throw signInError ?? new Error('No session was created')

const routesResponse = await fetch(`${apiUrl}/v1/routes`, {
  headers: { Authorization: `Bearer ${signInData.session.access_token}` },
})
if (!routesResponse.ok) {
  throw new Error(`Authenticated API request failed with HTTP ${routesResponse.status}`)
}

await client.auth.signOut()

console.log(JSON.stringify({
  accountCreated: Boolean(signUpData.user),
  emailConfirmed,
  signedIn: true,
  authenticatedApiStatus: routesResponse.status,
}))
