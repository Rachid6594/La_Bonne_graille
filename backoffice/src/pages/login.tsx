import { useState, type FormEvent } from 'react'
import { Navigate } from 'react-router'

import { LogoMark, Wordmark } from '@/components/logo'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useAuth } from '@/lib/auth'

export function LoginPage() {
  const { user, login } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)

  if (user) return <Navigate to="/" replace />

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError('')
    setPending(true)
    try {
      await login(email, password)
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : 'Connexion impossible.')
    } finally {
      setPending(false)
    }
  }

  return (
    <div className="grid min-h-svh grid-rows-[auto_1fr] md:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] md:grid-rows-none">
      <aside className="flex flex-col justify-between gap-8 bg-sidebar px-6 py-5 text-sidebar-foreground md:p-12">
        <div className="flex items-center gap-3 text-white">
          <LogoMark className="size-11" />
          <Wordmark className="text-2xl" />
        </div>
        <div className="hidden max-w-sm md:block">
          <p className="font-heading text-3xl leading-tight font-bold text-white md:text-4xl">Les lieux proposés passent par ici avant d'arriver sur la carte.</p>
          <p className="mt-3 text-sm">Espace de modération : lieux proposés, avis, signalements.</p>
        </div>
      </aside>
      <main className="flex items-center justify-center p-6 md:p-12">
        <div className="w-full max-w-sm">
          <h1 className="text-2xl font-bold tracking-tight">Connexion</h1>
          <p className="mt-1 text-sm text-muted-foreground">Réservée aux administrateurs.</p>
          <form className="mt-6 flex flex-col gap-4" onSubmit={submit}>
            <div className="flex flex-col gap-2">
              <Label htmlFor="email">Email</Label>
              <Input id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="password">Mot de passe</Label>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            <Button type="submit" size="lg" disabled={pending}>
              {pending ? 'Connexion...' : 'Se connecter'}
            </Button>
          </form>
        </div>
      </main>
    </div>
  )
}
