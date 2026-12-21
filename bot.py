from __future__ import annotations

import os
import ast
import sys
import json
import time
import consts
import random
import aiohttp
import nextcord
import operator
import traceback
import achievements
from tasks import Task
from commands import BotCommands
from nextcord.ext import tasks, commands

Member = nextcord.User | nextcord.Member

class MessageVotes:
	def __init__(self, data:dict = {}):
		self.votes:int = 0
		self.title:str = "" # max 25 letters
		self.channel:int = 0

		for key, value in data.items():
			if hasattr(self, key) and isinstance(value, type(self.__dict__[key])):
				self.__dict__[key] = data[key]

class UserData:
	def __init__(self, data:dict = {}):
		self.roleSave:list[int] = []
		self.bombed:int = 0
		self.cmdTimestamp:float = 0
		self.recoverCodes:list[str] = []
		self.votes:dict[int, MessageVotes] = {}

		for key, value in data.items():
			if key == "votes":
				self.votes = {int(key): MessageVotes(value) for key, value in value.items()}
			elif hasattr(self, key) and isinstance(value, type(self.__dict__[key])):
				self.__dict__[key] = data[key]

class AccountBot(commands.Bot):
	logsChannel:nextcord.TextChannel | None = None
	userDatabase:dict[int, UserData] = {}
	tasksQueue:list[Task] = []
	commit = ""
	counts = [[1, 0, 0], [1, 0, 0]]

	@tasks.loop(seconds=1)
	async def taskLoop(self):
		if self.tasksQueue:
			await self.tasksQueue.pop().handler()

	# BOT UTILITIES
	def getDataFromMember(self, member:Member) -> UserData:
		if member.id not in self.userDatabase:
			self.userDatabase[member.id] = UserData()
		return self.userDatabase[member.id]

	@tasks.loop(minutes=10)
	async def basicChanges(self):
		await self.change_presence(
			activity=nextcord.CustomActivity(
				random.choice([
					"*not* Made by TheTrueAccount_2",
					"may i pls get gbs of chart pls pls pls plspslsplspls",
					"420",
					"VDaB news: Community is still a dumpster fire",
					"i exist, totally i do.",
					"shame that nobody knows i exist",
					"Go go gadget documents.",
					"I will come in and ruin- i mean make your day!",
					f"I have a total of {len(self.tasksQueue)} tasks to do, be right back!",
					"don't use bandu, instead use me!", # lancey joke
					"psst, message 'rbot is epic' exactly for an achievement!",
					"you are coolio",
					(lambda mode: f"On {"BASIC" if mode else "HARD"}, we're on count {self.counts[mode][0]}!")(random.randint(0, 1)),
					f"Hello, I have gathered information on {len(self.userDatabase)} members. It is very bad."
				])
			)
		)

		dataPath = "data/users.json"
		tmpPath = f"{dataPath}.tmp"
		with open(tmpPath, "w") as f:
			json.dump(self.userDatabase, f, default=lambda obj: obj.__dict__, separators=(",", ":"))
		os.replace(tmpPath, dataPath)

	@tasks.loop(minutes=30)
	async def autoUpdate(self):
		commit = ""
		async with aiohttp.ClientSession() as session:
			async with session.get("https://api.github.com/repos/NAEL2XD/accounts-bot/commits") as r:
				try:
					r.raise_for_status()
				except aiohttp.ClientResponseError:
					return
				commit = str((await r.json())[0]["sha"]).strip().lower()

		if commit in (self.commit, ""):
			return

		self.basicChanges.cancel()
		await self.basicChanges()

		with open("data/commit.txt", "w") as f:
			f.write(commit)

		with open("restart.sh", "w") as f:
			f.write(consts.RESTART_SCRIPT)

		os.chmod("restart.sh", 0o755)
		os.execvp("/bin/bash", ["bash", "restart.sh"])

	async def tryDM(self, message:str, member:Member):
		try:
			await member.send(message)
		except:
			pass

	async def voteHandler(self, message:nextcord.Message, uid:int = 0):
		if (
			not isinstance(message.channel, nextcord.TextChannel) or
			not isinstance(message.channel.category, nextcord.CategoryChannel) or
			message.channel.category.id not in consts.COMMUNITY_IDS or
			not isinstance(message.author, nextcord.Member)
		): return

		content = message.content
		medias = message.attachments
		if message.snapshots:
			content = message.snapshots[0].content
			medias.extend(message.snapshots[0].attachments)

		if any((x.content_type or "").split("/")[0].lower() in ("image", "video", "audio") for x in medias):
			emojiDict = {str(emoji): emoji.count for emoji in message.reactions if str(emoji) in ["⬆️", "⬇️"] and emoji.me}
			for emoji in ["⬆️", "⬇️"]: # KeyError goes bye.
				if emoji not in emojiDict:
					await message.add_reaction(emoji)
					emojiDict[emoji] = 1

			if len(content) > 25:
				content = content[:25] + "..."

			votes = MessageVotes()
			votes.title = content
			votes.channel = message.channel.id
			votes.votes = emojiDict["⬆️"] - emojiDict["⬇️"]
			self.getDataFromMember(message.author).votes[message.id] = votes

			if emojiDict["⬇️"] > 1:
				return

			responsible = ""
			if uid:
				responsible = f"\n\n-# Also, The person responsible for this achievement is https://discord.com/users/{uid}"

			if emojiDict["⬆️"] >= 10:
				await achievements.unlock(
					message.author, 1473009251399110687, # Everyone Loves It
					"# Congratulations!!\n\n"
					f"Your [post]({message.jump_url}) there was a massive success!\n\n"
					"Because your post didn't even get a single downvote, and has more than 10 upvotes, that means you now have gotten the `Everyone Loves It!!` role!\n\n"
					"Check your profile, it should be there now, and have fun with your new role!"
					+ responsible
				)
			if emojiDict["⬆️"] >= 25:
				await achievements.unlock(
					message.author, 1570122920380997713, # World Famous
					f"omg i'm such a biggest biggest biggest fan of your [work]({message.jump_url}) that i wanna have you as my partner\n\n"
					"please sign my totally made achievement signature and you'll be the famous world star!!!!!"
					+ responsible
				)

	async def countHandler(self, message:nextcord.Message):
		if message.channel.id not in consts.COUNTING_IDS:
			return

		safeZone = message.channel.id == consts.COUNTING_IDS[1]
		same = self.counts[safeZone][1] == message.author.id
		if same and safeZone:
			return await message.delete()

		ops = {
			ast.Add: operator.add,
			ast.Sub: operator.sub,
			ast.Mult: operator.mul,
			ast.Div: operator.truediv,
			ast.Pow: operator.pow,
			ast.USub: operator.neg
		}

		def visit(n:ast.expr) -> float | None:
			if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
				return n.value

			if isinstance(n, (ast.BinOp, ast.UnaryOp)) and type(n.op) in ops:
				t = ops[type(n.op)]
				if isinstance(n, ast.BinOp):
					return t(visit(n.left), visit(n.right))
				return t(visit(n.operand))

			return None

		result = None
		try:
			result = int(message.content if safeZone else visit(ast.parse(message.content, mode="eval").body))
		except Exception:
			pass

		if result is None:
			if safeZone:
				await message.delete()
			return # invalid syntax
		self.counts[safeZone][1] = message.author.id

		old = self.counts[safeZone][0]
		wrong = old != result or same
		self.counts[safeZone][0] += (-old + 1) * (1 - safeZone) if wrong else 1
		with open(f"data/{"BASIC" if safeZone else "HARD"}.txt", "w") as f:
			f.write(str(self.counts[safeZone][0]))

		if wrong and safeZone:
			await message.delete()
		elif not safeZone:
			await message.add_reaction("❌" if wrong else "✅")
			if wrong:
				for i in range(1, 3):
					self.counts[safeZone][i] = 0
				await message.reply((
					"hey dummy, no counting twice. you learned that in kindergarten, don't you?"
					if same else
					f"***WOW***, you failed miserably. All you had to do is write **{old}** but instead you sent **{result}**."
				) + "\n\nfor being a stinky poo poo, the counter loses :joy: go back to square 1")

		if not wrong:
			self.counts[safeZone][2] = message.id

	# CURRENT CONFIG
	def __init__(self):
		super().__init__(intents=nextcord.Intents.all())
		if os.path.exists("data/users.json"):
			with open("data/users.json", "r") as f:
				self.userDatabase = {int(key): UserData(value) for key, value in dict(json.load(f)).items()}

		if os.path.exists("data/commit.txt"):
			with open("data/commit.txt", "r") as f:
				self.commit = f.read()

		for i, mode in enumerate(["HARD", "BASIC"]):
			p = f"data/{mode}.txt"
			if os.path.exists(p):
				with open(p, "r") as f:
					self.counts[i][0] = int(f.read())

		os.makedirs("data/ids", exist_ok=True)

	async def on_ready(self):
		print(f"Logged on as {self.user}!")

		if (
			(guild := self.get_guild(consts.GUILD_ID)) and
			(logs := guild.get_channel(1179012815479115786)) and
			isinstance(logs, nextcord.TextChannel)
		): self.logsChannel = logs

		try:
			self.taskLoop.start()
			self.basicChanges.start()
			if os.getenv("D_TESTING") != "1":
				self.autoUpdate.start()
		except RuntimeError:
			pass

	async def on_member_join(self, member:nextcord.Member):
		age = time.time() - member.created_at.timestamp()
		if age < consts.MINIMUM_AGE:
			days = round(age / 86400, 1)
			await member.kick(reason=f"Not old enough to join this server ({days} days old)")
			await self.tryDM(
				f"Hey {member.name}, thanks for joining Account's Folder\n\n"
				"You're seeing this DM because your account is **NOT** old enough to join Account's Folder\n\n"
				f"Your account's creation is `{member.created_at.strftime("%d-%m-%Y %H:%M:%S")}` (`{days} days`), "
				"when Account's Folder requires all users to be more than 14 days old.\n\n"
				f"Wait about `{round((consts.MINIMUM_AGE - age) / 86400, 1)} days` to be able to access this server again!\n\n"
				f"-# You can join back in this server if you're old enough: https://discord.gg/dsRUP9MAxY",
				member
			)
			return

		for roleID in self.getDataFromMember(member).roleSave:
			try:
				if (role := member.guild.get_role(roleID)):
					await member.add_roles(role)
			except:
				pass

	async def on_member_remove(self, member:nextcord.Member):
		self.getDataFromMember(member).roleSave = [role.id for role in member.roles]

	async def on_raw_reaction_add(self, m:nextcord.RawReactionActionEvent):
		if isinstance(cID := self.get_channel(m.channel_id), nextcord.TextChannel) and m.member:
			await self.voteHandler(await cID.fetch_message(m.message_id), m.member.id)

	async def on_message(self, message:nextcord.Message):
		isSelf = message.author == self.user
		if isSelf or not isinstance(message.channel, nextcord.TextChannel):
			if isinstance(message.channel, nextcord.DMChannel) and self.logsChannel and not isSelf:
				await (await message.forward(self.logsChannel)).reply(f"From {message.author.mention}")
			return

		# Miserable Features
		await self.voteHandler(message)
		await self.countHandler(message)

		# i was bored ok?
		if isinstance(message.author, nextcord.Member):
			if random.random() >= 0.999:
				await achievements.unlock(message.author, 1534330974807130172, "your did it, you're gain achievement") # You did it!
			if message.content == "rbot is epic":
				await achievements.unlock(
					message.author, 1558236812143755375, # Status Witch Hunt
					"The almighty wizard of rBot has given you the magic of this wicked role within that passage. "
					"Therefore the passage of this mighty achievement is awarded solely for you, ye *wizard!*"
				)

	async def countFairness(self, message:nextcord.Message, deleted:bool):
		cnt = self.counts[message.channel.id == consts.COUNTING_IDS[1]]
		if message.channel.id in consts.COUNTING_IDS and cnt[2] == message.id:
			if not deleted:
				await message.delete()
			await message.channel.send(f"{message.author.mention}: {cnt[0] - 1}")

	async def on_raw_message_delete(self, message:nextcord.RawMessageDeleteEvent):
		if message.cached_message is not None:
			await self.countFairness(message.cached_message, True)

	async def on_message_edit(self, _, message:nextcord.Message):
		await self.countFairness(message, False)

	# Error Handling
	async def handleErr(self, exception:str, send:str):
		with open("data/exception.txt", "w", encoding="utf-8") as f:
			f.write(exception)

		if (user := self.get_user(786639413282209802)):
			await user.send(send, file=nextcord.File("data/exception.txt", "exception.txt"))
			os.remove("data/exception.txt")

	async def on_error(self, *errors):
		await self.handleErr(traceback.format_exc(), f"# New Exception Occurred!\n`{list(errors)}`")

	async def on_application_command_error(self, interaction:nextcord.Interaction, exception:nextcord.ApplicationError):
		error = str(interaction.application_command)
		if interaction.application_command:
			error = interaction.application_command.error_name

		await self.handleErr(
			"\n".join(traceback.format_exception(type(exception), exception, exception.__traceback__)),
			"# New Exception Occurred!\n"
			f"- Reason: `{exception}`\n"
			f"- Interaction: `{error}`"
		)

if __name__ == "__main__":
	self = AccountBot()
	self.add_cog(BotCommands(self))
	self.run(sys.argv[1])