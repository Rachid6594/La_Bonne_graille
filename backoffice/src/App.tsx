import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Separator } from '@/components/ui/separator'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { TooltipProvider } from '@/components/ui/tooltip'

const demoPlaces = [
  { id: 1, name: 'Marché Central', status: 'actif' },
  { id: 2, name: 'Food Court Nord', status: 'brouillon' },
]

function App() {
  return (
    <TooltipProvider>
      <div className="min-h-svh bg-background text-foreground">
        <header className="border-b px-6 py-4">
          <div className="mx-auto flex max-w-5xl items-center justify-between gap-4">
            <div>
              <p className="text-sm text-muted-foreground">Backoffice</p>
              <h1 className="text-xl font-semibold tracking-tight">GrailleMap Admin</h1>
            </div>
            <Button>Nouveau lieu</Button>
          </div>
        </header>

        <main className="mx-auto flex max-w-5xl flex-col gap-6 px-6 py-8">
          <Card>
            <CardHeader>
              <CardTitle>Lieux</CardTitle>
              <CardDescription>
                Administration React + shadcn/ui branchée sur l’API Django.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <Input placeholder="Rechercher un lieu…" />
              <Separator />
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>ID</TableHead>
                    <TableHead>Nom</TableHead>
                    <TableHead>Statut</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {demoPlaces.map((place) => (
                    <TableRow key={place.id}>
                      <TableCell>{place.id}</TableCell>
                      <TableCell>{place.name}</TableCell>
                      <TableCell>
                        <Badge variant={place.status === 'actif' ? 'default' : 'secondary'}>
                          {place.status}
                        </Badge>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </main>
      </div>
    </TooltipProvider>
  )
}

export default App
