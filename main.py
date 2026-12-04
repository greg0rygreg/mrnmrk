from time import time

start = time()

import os, random, re, aiofiles

import simdjson, discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

class MerenusMarkov(commands.Bot):
  async def async_cleanup(self):
      print("\nClean up")
      async with aiofiles.open("transitions/phrases.json", "w") as f:
        await f.write(simdjson.dumps(transitions, indent=0))
      print(f"Saved {len(transitions)} states")

  async def close(self):
      await self.async_cleanup()
      await super().close()

bot = MerenusMarkov(command_prefix="m;", intents=discord.flags.Intents.all())

transitions: dict[str, list[str]] = {}
names: dict[str, str]
names_alt: dict[str, str]
slurs: list[str] = []

with open("transitions/phrases.json", "r") as f:
  transitions = simdjson.load(f)
print(f"{len(transitions)} phrase states loaded")

with open("transitions/names.json", "r") as f:
  names = simdjson.load(f)
with open("transitions/names_alt.json", "r") as f:
  names_alt = simdjson.load(f)
print(f"{len(names) + len(names_alt)} name states loaded")

with open("Swear_20Words.txt", "r") as f:
  slurs = f.read().split("\n")
print(f"{len(slurs)} naughty words loaded")

end: float

def add_transition(transition: str) -> None:
  if not transition.strip(): return
  _t = transition.split("\n")
  t = []
  for j in _t:
    t.extend(j.split(" "))
  t = [x for x in t if x.strip()]
  t = [x for x in t if x.lower() not in slurs]
  t = [x for x in t if not re.search(r"<.+>", x)]
  t = [x for x in t if not re.search(r"https?:/+", x.lower())]
  print(f"\"{transition}\" {t}", end="\n")
  for i, st in enumerate(t):
    n = t[0] if i == len(t) - 1 else t[i+1]
    if st.lower() == n.lower(): continue
    if not transitions.get(st): transitions[st] = []
    transitions[st].append(n)

def generate_phrase(word_count: int) -> str:
  c = ""
  m2 = ""
  try:
    for i in range(word_count):
      while not transitions.get(c):
        c = random.choice(list(transitions.keys()))
      v = random.choice(transitions[c])
      c = v
      m2 += f"{v} "
  except IndexError:
    m2 = "(empty)"

  return m2

def generate_name(letter_count: int, alt: bool = False) -> str:
  t_matrix = names if not alt else names_alt
  c = ""
  m2 = ""
  try:
    for i in range(letter_count):
      while not t_matrix.get(c):
        c = random.choice(list(t_matrix.keys()))
      v = random.choice(t_matrix[c])
      c = v
      m2 += v
  except IndexError:
    m2 = "john"

  return m2.title()

@bot.event
async def on_ready():
  global end
  bot.owner_id = int(os.getenv("OWNER"))
  await bot.tree.sync()
  await bot.change_presence(activity=discord.CustomActivity(name=generate_phrase(10)))
  print(f"{bot.user.name} is ready")

  end = time()
  print(f"Loaded everything in {round(end-start, 4)}s")


@bot.tree.command(name="ping", description="Shows how long I take to answer (and some other things)")
@discord.app_commands.describe(nerdy="Show extra debug info (default: False)")
@discord.app_commands.allowed_installs(guilds=True, users=True)
@discord.app_commands.allowed_contexts(guilds=True, dms=True, private_channels=True)
async def ping(c: discord.Interaction, nerdy: bool = False):
  await c.response.defer()
  a = 0
  for b in transitions:
    a += len(b)

  e = discord.Embed(color = discord.Color.random(), title="Stats for nerds")
  e.add_field(name=":wireless: Latency", value=f"{round(bot.latency*1000, 2)}ms")
  e.add_field(name=":speech_balloon: Phrase states", value=len(transitions))
  e.add_field(name=":speech_balloon: Phrase transitions", value=a)
  e.add_field(name=":person: Name states", value=len(names))
  e.add_field(name=":person: Name transitions", value="\n".join([f"`{k}: {len(names[k])}`" for k in names.keys()]))
  e.add_field(name=":person: Name states (alternate)", value=len(names_alt))
  e.add_field(name=":person: Name transitions (alternate)", value="\n".join([f"`{k}: {len(names_alt[k])}`" for k in names_alt.keys()]))
  e.add_field(name=":arrows_clockwise: Startup time", value=f"{round(end-start, 4)}s")

  if nerdy:
    await c.followup.send("Pong!", embed=e)
  else:
    await c.followup.send(f"Pong!\n:wireless: Latency: {round(bot.latency*1000, 2)}ms")



trans = discord.app_commands.Group(name="transitions", description="Transitions and states related commands")

@trans.command(name="save", description="Owner only; save my transitions for testing")
async def save_transitions(c: discord.Interaction):
  if c.user.id != bot.owner_id:
    await c.response.send_message("You're not the owner.", ephemeral=True)
    return
  async with aiofiles.open("transitions/phrases.json", "w") as f:
    await f.write(simdjson.dumps(transitions, indent=0))
  await c.response.send_message("Saved.")

@trans.command(name="load", description="Owner only; reload my transitions for manual profanity check")
async def load_tendencies(c: discord.Interaction):
  if c.user.id != bot.owner_id:
    await c.response.send_message("You're not the owner.", ephemeral=True)
    return
  global transitions
  async with aiofiles.open("transitions/phrases.json", "r") as f:
    transitions = simdjson.loads(await f.read())
  await bot.change_presence(activity=discord.CustomActivity(name=generate_phrase(10)))
  await c.response.send_message("Loaded.")

@trans.command(name="add", description="Owner only; train me on X amount of messages in this channel")
@discord.app_commands.describe(amount="Message count (default: 50)")
async def train(c: discord.Interaction, amount: int = 50):
  if c.user.id != bot.owner_id:
    await c.response.send_message("You're not the owner.", ephemeral=True)
    return
  await c.response.defer()
  try:
    before = len(transitions)
    async for m in c.channel.history(limit=amount):
      if m.author.bot or m.content.startswith("m;"): continue
      add_transition(m.content)
    after = len(transitions)
    await c.followup.send(f"Added {after-before} states.")
  except discord.Forbidden:
    await c.followup.send("Can't read channel messages. Ask the owner if he gave me the Read Message History permission?")

@trans.command(name="clear", description="Owner only; clear EVERY SINGLE TRANSITION. THIS IS (almost) IRREVERSABLE.")
async def clear(c: discord.Interaction):
  if c.user.id != bot.owner_id:
    await c.response.send_message("You're not the owner.", ephemeral=True)
    return
  global transitions
  transitions = {}
  await c.response.send_message("Cleared. It's all gone, unless you unexpectedly terminate the python process.")

@trans.command(name="text_train", description="Owner only; train me with a text file")
@discord.app_commands.describe(file="Text file")
async def file_train(c: discord.Interaction, file: discord.Attachment):
  if c.user.id != bot.owner_id:
    await c.response.send_message("You're not the owner.", ephemeral=True)
    return
  await c.response.defer()
  if (file.content_type or "None;None").split(";")[0] != "text/plain":
    await c.followup.send("A text file was not provided.")
    return
  d = await file.read()
  before = len(transitions)
  for m in d.decode().split("\n"):
    if m.strip().startswith("m;"): continue
    add_transition(m.strip())
  after = len(transitions)
  await c.followup.send(f"Added {after-before} states.")

generate = discord.app_commands.Group(name="generate", description="Commands related to Markov chains generated content")

@generate.command(name="phrase", description="Generates a phrase using Markov chains (train me by speaking!)")
@discord.app_commands.describe(count="Word count (default: from 10 to 100)")
async def genP(c: discord.Interaction, count: int = random.randint(10, 100)):
  await c.response.defer()
  try:
    await c.followup.send(generate_phrase(count))
  except discord.HTTPException:
    await c.followup.send("Final message too long. Probably.")

@generate.command(name="name", description="Generates a name using Markov chains")
@discord.app_commands.describe(count="Letter count (default: 10)", alternate="Use alternate transition matrix (default: False)")
async def genN(c: discord.Interaction, count: int = 10, alternate: bool = False):
  await c.response.defer()
  try:
    await c.followup.send(generate_name(count, alternate))
  except discord.HTTPException:
    await c.followup.send("Final message too long. Probably.")

bot.tree.add_command(trans)
bot.tree.add_command(generate)

@bot.event
async def on_message(m: discord.Message):
  await bot.process_commands(m)
  if m.author.bot or m.content.startswith("m;") or not m.content.strip(): return
  if m.content.strip() != bot.user.mention: add_transition(m.content)
  else:
    async with m.channel.typing():
      m2 = generate_phrase(random.randint(10, 100))
    await m.channel.send(m2)

bot.run(os.getenv("TOKEN"))
