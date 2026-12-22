import discord
from discord.ext import commands
import json
import os
from datetime import datetime, date

TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

def carregar(nome):
    try:
        with open(nome, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

def salvar(nome, dados):
    with open(nome, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=2, ensure_ascii=False)

@bot.event
async def on_ready():
    print(f"Logado como {bot.user}")
    @bot.command()
async def checkin(ctx):
    hoje = str(date.today())
    dados = carregar("checkin.json")
    user_id = str(ctx.author.id)
    if user_id in dados and dados[user_id].get("ultimo") == hoje:
        await ctx.send(f"{ctx.author.mention} tu já fez check-in hoje! Volta amanhã.")
        return
    dados[user_id] = {"ultimo": hoje, "total": dados.get(user_id, {}).get("total", 0) + 1, "nome": ctx.author.name}
    salvar("checkin.json", dados)
    await ctx.send(f"✅ {ctx.author.mention} check-in feito! Total: {dados[user_id]['total']} dias")

@bot.command()
async def ranking(ctx):
    dados = carregar("checkin.json")
    if not dados:
        await ctx.send("Ninguém fez check-in ainda.")
        return
    ordenado = sorted(dados.items(), key=lambda x: x[1].get("total", 0), reverse=True)[:10]
    texto = "🏆 **RANKING CHECK-IN**\n"
    for i, (uid, info) in enumerate(ordenado, 1):
        texto += f"{i}º - {info.get('nome', 'User')} - {info.get('total', 0)} dias\n"
    await ctx.send(texto)
    @bot.command()
async def fila(ctx):
    dados = carregar("ranking.json")
    lista = dados.get("fila", [])
    if not lista:
        await ctx.send("Fila vazia! Digita `!entrar` pra entrar.")
        return
    texto = "📋 **FILA:**\n"
    for i, nome in enumerate(lista, 1):
        texto += f"{i}º - {nome}\n"
    await ctx.send(texto)

@bot.command()
async def entrar(ctx):
    dados = carregar("ranking.json")
    lista = dados.get("fila", [])
    nome = ctx.author.name
    if nome in lista:
        await ctx.send(f"{ctx.author.mention} tu já tá na fila!")
        return
    lista.append(nome)
    dados["fila"] = lista
    salvar("ranking.json", dados)
    await ctx.send(f"✅ {ctx.author.mention} entrou na fila! Posição: {len(lista)}º")

@bot.command()
async def sair(ctx):
    dados = carregar("ranking.json")
    lista = dados.get("fila", [])
    nome = ctx.author.name
    if nome not in lista:
        await ctx.send("Tu nem tá na fila.")
        return
    lista.remove(nome)
    dados["fila"] = lista
    salvar("ranking.json", dados)
    await ctx.send(f"👋 {ctx.author.mention} saiu da fila.")
    @bot.command()
async def limparfila(ctx):
    if not ctx.author.guild_permissions.administrator:
        await ctx.send("Só admin pode limpar a fila!")
        return
    salvar("ranking.json", {"fila": []})
    await ctx.send("🧹 Fila limpa!")

@bot.command()
async def comandos(ctx):
    await ctx.send("**Comandos:**\n`!checkin` - fazer check-in do dia\n`!ranking` - ver ranking\n`!fila` - ver fila\n`!entrar` - entrar na fila\n`!sair` - sair da fila\n`!limparfila` - limpar fila (só admin)")

bot.run(TOKEN)