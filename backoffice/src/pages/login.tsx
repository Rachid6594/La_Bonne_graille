import { useState, type FormEvent } from 'react'
import { EyeIcon, EyeOffIcon } from 'lucide-react'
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
  const [showPassword, setShowPassword] = useState(false)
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
      <aside className="flex flex-col justify-between gap-8 border-b-[3px] border-foreground bg-[#FFAAC4] px-6 py-5 text-foreground md:border-r-[3px] md:border-b-0 md:p-12">
        <div className="flex items-center gap-3">
          <LogoMark className="size-11" />
          <Wordmark className="text-2xl" />
        </div>
        <div className="hidden max-w-sm md:block">
          <p className="font-heading text-3xl leading-tight md:text-4xl">Les lieux proposés passent par ici avant d'arriver sur la carte.</p>
          <p className="mt-3 text-sm font-semibold text-muted-foreground">Espace de modération : lieux proposés, avis, signalements.</p>
        </div>
      </aside>
      <main className="flex items-center justify-center bg-background p-6 md:p-12">
        <div className="w-full max-w-sm">
          <h1 className="text-3xl">Connexion</h1>
          <p className="mt-1 text-sm font-semibold text-muted-foreground">Réservée à l'équipe GrailleMap.</p>
          <form className="mt-6 flex flex-col gap-4" onSubmit={submit}>
            <div className="flex flex-col gap-2">
              <Label htmlFor="email">Email</Label>
              <Input id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="password">Mot de passe</Label>
              <div className="relative">
                <Input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="pr-10"
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  className="absolute top-1/2 right-1 -translate-y-1/2 text-muted-foreground"
                  onClick={() => setShowPassword((visible) => !visible)}
                  aria-label={showPassword ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}
                  aria-pressed={showPassword}
                >
                  {showPassword ? <EyeOffIcon /> : <EyeIcon />}
                </Button>
              </div>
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
