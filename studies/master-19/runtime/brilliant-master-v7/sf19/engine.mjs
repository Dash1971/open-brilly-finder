import start from './sf_19_smallnet.js'
import { createInterface } from 'node:readline'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
const engine = await start({ listen: line => console.log(line), onError: line => console.error(line) })
const net = readFileSync(new URL('./nn-61e7af4bb97d.nnue', import.meta.url))
if (createHash('sha256').update(net).digest('hex') !== '61e7af4bb97d51eeeb25d322916f86513b5cd3a827ce189c98c6e31946f99e5b') throw Error('Bad small net')
engine.setNnueBuffer(net,0)
const input = createInterface({input:process.stdin, crlfDelay:Infinity})
input.on('line', line => {
  if (line.trim()==='quit') process.exit(0)
  engine.uci(line)
})
input.on('close', () => process.exit(0))
