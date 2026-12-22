import discord
from discord.ext import commands
import json
import os
import asyncio
from datetime import date

TOKEN = os.getenv("DISCORD_TOKEN")
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True
bot = commands.Bot(command_prefix="!", intents=intents)

def carregar(nome):
    try:
        with open(nome, "r") as f:
            return json.load(f)
    except:
        return {}

def salvar(nome, dados):
    with open(nome, "w") as f:
        json.dump(dados, f, indent=2)

fila_atual = {"dono": None, "modo": "1x1", "jogadores": [], "time1": [], "time2": [], "ganhador": None, "mvp": None, "confirmas": set(), "ultimo_clique": {}}
partida_ativa = {}

@bot.event
async def on_ready():
    print(f"Bot online como {bot.user}")

@bot.command()
async def checkin(ctx):
    dados = carregar("checkin.json")
    uid = str(ctx.author.id)
    hoje = str(date.today())
    if uid in dados and dados[uid].get("ultimo") == hoje:
        await ctx.send("Tu ja fez check-in hoje!")
        return
    if uid not in dados:
        dados[uid] = {"ultimo": "", "total": 0, "nome": ctx.author.name}
    dados[uid]["total"] += 5
    dados[uid]["ultimo"] = hoje
    dados[uid]["nome"] = ctx.author.name
    salvar("checkin.json", dados)
    await ctx.send(f"{ctx.author.mention} check-in feito! +5 pontos. Total: {dados[uid]['total']}")

@bot.command()
async def ranking(ctx):
    dados = carregar("checkin.json")
    if not dados:
        await ctx.send("Ninguem tem pontos ainda.")
        return
    lista = sorted(dados.items(), key=lambda x: x[1].get("total", 0), reverse=True)[:10]
    texto = "RANKING\n"
    for i, (uid, info) in enumerate(lista, 1):
        texto += f"{i}. {info.get('nome', uid)} - {info.get('total', 0)} pontos\n"
    await ctx.send(texto)

@bot.command()
async def setpontos(ctx, membro: discord.Member, valor: int):
    if not ctx.author.guild_permissions.administrator:
        await ctx.send("So ADM do servidor pode usar isso.")
        return
    dados = carregar("checkin.json")
    uid = str(membro.id)
    if uid not in dados:
        dados[uid] = {"ultimo": "", "total": 0, "nome": membro.name}
    dados[uid]["total"] = valor
    dados[uid]["nome"] = membro.name
    salvar("checkin.json", dados)
    await ctx.send(f"{membro.mention} agora ta com {valor} pontos!")

async def dar_pontos(ganhadores, mvp_id):
    dados = carregar("checkin.json")
    for uid in ganhadores:
        uid_str = str(uid)
        if uid_str not in dados:
            dados[uid_str] = {"ultimo": "", "total": 0, "nome": f"Jogador {uid}"}
        dados[uid_str]["total"] += 25
    mvp_str = str(mvp_id)
    if mvp_str not in dados:
        dados[mvp_str] = {"ultimo": "", "total": 0, "nome": "MVP"}
    dados[mvp_str]["total"] += 10
    salvar("checkin.json", dados)

class FinalizarView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(SelectGanhador())
        self.add_item(SelectMVP())

    @discord.ui.button(label="Confirmar como Capitao", style=discord.ButtonStyle.green)
    async def confirmar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not fila_atual["time1"] or not fila_atual["time2"]:
            await interaction.response.send_message("Times ainda nao formados.", ephemeral=True)
            return
        capitaes = [fila_atual["time1"][0], fila_atual["time2"][0]]
        if interaction.user.id not in capitaes and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("So os 2 capitaes podem confirmar.", ephemeral=True)
            return
        if fila_atual["ganhador"] is None or fila_atual["mvp"] is None:
            await interaction.response.send_message("Seleciona o ganhador e o MVP primeiro.", ephemeral=True)
            return
        fila_atual["confirmas"].add(interaction.user.id)
        if len(fila_atual["confirmas"]) < 2 and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(f"Capitao confirmou! Falta {2 - len(fila_atual['confirmas'])} confirmacao.", ephemeral=False)
            return
        ganhadores = fila_atual["time1"] if fila_atual["ganhador"] == 1 else fila_atual["time2"]
        await dar_pontos(ganhadores, fila_atual["mvp"])
        await interaction.response.send_message(f"Partida finalizada! Time {fila_atual['ganhador']} +25 pontos. MVP <@{fila_atual['mvp']}> +10 pontos.", ephemeral=False)
        fila_atual["jogadores"] = []
        fila_atual["time1"] = []
        fila_atual["time2"] = []
        fila_atual["ganhador"] = None
        fila_atual["mvp"] = None
        fila_atual["confirmas"] = set()
        fila_atual["dono"] = None

class SelectGanhador(discord.ui.Select):
    def __init__(self):
        super().__init__(placeholder="Selecionar time ganhador manualmente", options=[discord.SelectOption(label="Time 1 ganhou", value="1"), discord.SelectOption(label="Time 2 ganhou", value="2")])
    async def callback(self, interaction: discord.Interaction):
        fila_atual["ganhador"] = int(self.values[0])
        await interaction.response.send_message(f"Ganhador selecionado: Time {self.values[0]}", ephemeral=False)

class SelectMVP(discord.ui.Select):
    def __init__(self):
        opts = []
        for uid in fila_atual["jogadores"]:
            m = interaction_member = None
            opts.append(discord.SelectOption(label=f"Jogador {uid}", value=str(uid)))
        if not opts:
            opts = [discord.SelectOption(label="Nenhum jogador", value="0")]
        super().__init__(placeholder="Selecionar MVP manualmente - todos os jogadores", options=opts[:25])
    async def callback(self, interaction: discord.Interaction):
        if self.values[0] == "0":
            await interaction.response.send_message("Sem jogador.", ephemeral=True)
            return
        fila_atual["mvp"] = int(self.values[0])
        await interaction.response.send_message(f"MVP selecionado: <@{self.values[0]}>", ephemeral=False)

class MenuFila(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def delay_check(self, interaction):
        import time
        agora = time.time()
        ultimo = fila_atual["ultimo_clique"].get(interaction.user.id, 0)
        if agora - ultimo < 3:
            await interaction.response.send_message("Espera 3 segundos pra clicar de novo.", ephemeral=True)
            return False
        fila_atual["ultimo_clique"][interaction.user.id] = agora
        return True

    @discord.ui.button(label="Entrar na Fila", style=discord.ButtonStyle.green)
    async def entrar_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.delay_check(interaction):
            return
        if interaction.user.id in fila_atual["jogadores"]:
            await interaction.response.send_message("Tu ja ta na fila!", ephemeral=True)
            return
        fila_atual["jogadores"].append(interaction.user.id)
        if fila_atual["dono"] is None:
            fila_atual["dono"] = interaction.user.id
        await interaction.response.send_message(f"{interaction.user.mention} entrou! Fila: {len(fila_atual['jogadores'])}", ephemeral=False)

    @discord.ui.button(label="Sair da Fila", style=discord.ButtonStyle.red)
    async def sair_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.delay_check(interaction):
            return
        if interaction.user.id not in fila_atual["jogadores"]:
            await interaction.response.send_message("Tu nem ta na fila!", ephemeral=True)
            return
        fila_atual["jogadores"].remove(interaction.user.id)
        if fila_atual["dono"] == interaction.user.id:
            fila_atual["dono"] = fila_atual["jogadores"][0] if fila_atual["jogadores"] else None
        await interaction.response.send_message(f"{interaction.user.mention} saiu da fila!", ephemeral=False)

    @discord.ui.button(label="Expulsar", style=discord.ButtonStyle.gray)
    async def expulsar_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != fila_atual["dono"] and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("So quem puxou a fila ou ADM do servidor pode expulsar!", ephemeral=True)
            return
        if len(fila_atual["jogadores"]) <= 1:
            await interaction.response.send_message("Ninguem pra expulsar!", ephemeral=True)
            return
        expulso = fila_atual["jogadores"].pop()
        await interaction.response.send_message(f"<@{expulso}> foi expulso por <@{interaction.user.id}>", ephemeral=False)

    @discord.ui.button(label="Fechar Fila e Criar Partida", style=discord.ButtonStyle.blurple)
    async def fechar_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != fila_atual["dono"] and not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("So quem puxou ou ADM pode fechar.", ephemeral=True)
            return
        guild = interaction.guild
        jogadores = fila_atual["jogadores"][:]
        metade = len(jogadores) // 2
        fila_atual["time1"] = jogadores[:metade] if metade else jogadores[:1]
        fila_atual["time2"] = jogadores[metade:] if metade else jogadores[1:]
        overwrites_text = {guild.default_role: discord.PermissionOverwrite(read_messages=False)}
        canal_texto = await guild.create_text_channel(f"partida-id-senha-{fila_atual['modo']}", overwrites=overwrites_text)
        for uid in jogadores:
            membro = guild.get_member(uid)
            if membro:
                await canal_texto.set_permissions(membro, read_messages=True, send_messages=True)
        overwrites_t1 = {guild.default_role: discord.PermissionOverwrite(connect=False, view_channel=False)}
        overwrites_t2 = {guild.default_role: discord.PermissionOverwrite(connect=False, view_channel=False)}
        for uid in fila_atual["time1"]:
            m = guild.get_member(uid)
            if m:
                overwrites_t1[m] = discord.PermissionOverwrite(connect=True, view_channel=True)
        for uid in fila_atual["time2"]:
            m = guild.get_member(uid)
            if m:
                overwrites_t2[m] = discord.PermissionOverwrite(connect=True, view_channel=True)
        cal1 = await guild.create_voice_channel("CAL TIME 1", overwrites=overwrites_t1)
        cal2 = await guild.create_voice_channel("CAL TIME 2", overwrites=overwrites_t2)        await canal_texto.send(f"Partida criada! Modo {fila_atual['modo']}\nTime 1: {', '.join([f'<@{x}>' for x in fila_atual['time1}'])}\nTime 2: {', '.join([f'<@{x}>' for x in fila_atual['time2}'])}\nManda aqui o ID e a senha.\nCapitao Time 1: <@{fila_atual['time1'][0]}> | Capitao Time 2: <@{fila_atual['time2'][0]}>\nCal 1: {cal1.mention} | Cal 2: {cal2.mention}", view=FinalizarView())
        t1_texto = " ".join([f"<@{x}>" for x in fila_atual["time1"]])
t2_texto = " ".join([f"<@{x}>" for x in fila_atual["time2"]])
await canal_texto.send(f"Partida criada! Modo {fila_atual['modo']}\nTime 1: {t1_texto}\nTime 2: {t2_texto}\nManda aqui o ID e a senha.\nCapitao Time 1: <@{fila_atual['time1'][0]}> | Capitao Time 2: <@{fila_atual['time2'][0]}>", view=FinalizarView())

@bot.command()
async def fila(ctx, modo: str = "1x1"):
    modo = modo.lower().replace("v", "x").replace("X", "x")
    if modo not in ["1x1", "2x2", "3x3", "4x4"]:
        await ctx.send("Usa assim: !fila 1x1 ou !fila 2x2 ou !fila 3x3 ou !fila 4x4")
        return
    fila_atual["modo"] = modo
    fila_atual["jogadores"] = []
    fila_atual["dono"] = ctx.author.id
    fila_atual["time1"] = []
    fila_atual["time2"] = []
    fila_atual["ganhador"] = None
    fila_atual["mvp"] = None
    fila_atual["confirmas"] = set()
    embed = discord.Embed(title="MENU DA FILA", description=f"Modo: {modo}\nDono da fila: {ctx.author.mention}\nJogadores: 0", color=0x00ff00)
    embed.add_field(name="Como funciona", value="Aperta no botao pra entrar / sair.\nSo quem puxou ou ADM do servidor pode expulsar.\nGanhador: +25 pontos | MVP: +10 pontos", inline=False)
    await ctx.send(embed=embed, view=MenuFila())

bot.run(TOKEN)
