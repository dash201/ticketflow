// Lance la vraie API sur une base SQLite neuve, avec les données de démo.
// Les emails, affichés dans la console en développement, sont gardés pour que les tests suivent leurs liens.
import { spawn, spawnSync } from 'node:child_process'
import { createWriteStream, existsSync, mkdirSync, rmSync } from 'node:fs'
import { resolve } from 'node:path'

const front = resolve(import.meta.dirname, '..')
const back = resolve(front, '../back')
const data = resolve(front, 'e2e/.data')
const venv = resolve(front, process.platform === 'win32' ? '../.venv/Scripts/python.exe' : '../.venv/bin/python')
const python = process.env.PYTHON ?? (existsSync(venv) ? venv : 'python')

rmSync(data, { recursive: true, force: true })
mkdirSync(data)

const env = {
  ...process.env,
  DJANGO_SETTINGS_MODULE: 'config.settings.development',
  SECRET_KEY: 'cle-des-tests-de-bout-en-bout-sans-aucune-valeur-0123456789',
  SQLITE_PATH: resolve(data, 'db.sqlite3'),
  PYTHONUNBUFFERED: '1',
  PYTHONIOENCODING: 'utf-8',
}
for (const command of ['migrate', 'seed']) {
  const { status } = spawnSync(python, ['manage.py', command], { cwd: back, env, stdio: 'inherit' })
  if (status) process.exit(status)
}
const server = spawn(python, ['manage.py', 'runserver', '--noreload', '8001'], { cwd: back, env })
server.stdout.pipe(createWriteStream(resolve(data, 'emails.log')))
server.stderr.pipe(process.stderr)
server.on('exit', (code) => process.exit(code ?? 1))
for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => server.kill())
