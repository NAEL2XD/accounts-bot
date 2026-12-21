import os
import time
import heapq
import tasks
import consts
import random
import nextcord
import achievements
from functools import wraps
from nextcord.ext import commands
from typing import TYPE_CHECKING, Any, Callable 

if TYPE_CHECKING:
	from bot import AccountBot, UserData

class RawComponent(nextcord.Component):
	__slots__ = ("data",)
	def __init__(self, data: dict):
		self.data = data
	def to_dict(self) -> dict:
		return self.data

def cooldown(seconds:float):
	def decorator(func):
		@wraps(func)
		async def wrapper(self:"BotCommands", i:nextcord.Interaction, *args, **kwargs):
			if not i.user:
				return

			user = self.bot.getDataFromMember(i.user)
			left = user.cmdTimestamp - time.time() + seconds
			if left < 0:
				user.cmdTimestamp = time.time()
				return await func(self, i, *args, **kwargs)

			return await i.send(
				f"You are using this command way too quickly! Please wait about `{round(left, 2)} seconds` to run this command again, or wait until my message gets deleted automatically.",
				delete_after=left
			)
		return wrapper
	return decorator

sortings:dict[str, Callable[["UserData"], int]] = {
	"Bomb Counter": lambda user: user.bombed,
	"Total Upvotes": lambda user: sum(vote.votes for vote in user.votes.values())
}

class BotCommands(commands.Cog):
	def __init__(self, bot:"AccountBot"):
		self.bot = bot

	@nextcord.slash_command(description="Shows the current Help Command.", integration_types=[0, 1], contexts=[0, 1, 2])
	async def help(
		self,
		i:nextcord.Interaction,
		command:str = nextcord.SlashOption(
			description="The command to use from the choices.", 
			choices=sorted(os.listdir("data/help"))
		)
	):
		with open(f"data/help/{command}", "r") as f:
			await i.send(f"# Detailed Help about the command `/{command}`:\n\n{f.read()}")

	@nextcord.slash_command(description="Bomb someone else or just yourself!", integration_types=[0, 1], contexts=[0, 1, 2])
	@cooldown(10)
	async def bomb(
		self,
		i:nextcord.Interaction,
		member:nextcord.Member|None = nextcord.SlashOption(
			description="User to target and bomb, null to bomb yourself.", 
			required=False
		),
		addition:int|None = nextcord.SlashOption(
			description="OWNER OF BOT ONLY", 
			required=False
		)
	):
		if not i.user: # get out problems
			return

		increment = 1
		if addition is not None and i.user.id == 786639413282209802:
			increment = addition
		else:
			while random.random() < 0.5:
				increment += 1

		funnies = {
			1: "WOW! Mega BOMBED! user did explode not once but ***{} TIMES!***",
			5: "TACTICAL NUKE!!! user exploded a GRAND TOTAL OF __***{} TIMES!***__",
			10: "earth is explode 💥💥💥💥💥 due to the user being a {}x bomb addictive mind"
		}

		sender = "get bombed you bozo"
		for condition, message in funnies.items():
			if increment > condition:
				sender = message.format(increment)
			else:
				break

		user = member or i.user
		target = self.bot.getDataFromMember(user)
		target.bombed += increment

		await i.send(f"{user.mention} {sender} {':joy:' * increment}, user got bombed {target.bombed} times")
		if target.bombed >= 5:
			await achievements.unlock(user, 1475909457270804653, "# EXPLODE!") # Bomber Enthusiastic
		if increment >= 5 and isinstance(i.user, nextcord.Member):
			await achievements.unlock(i.user, 1505569438618091520, "Your town is destroyed, what are you gonna do about it?") # Well Donexplosion

	@nextcord.slash_command(description="Shows stats of all the achievements with details and such.", guild_ids=[consts.GUILD_ID])
	async def achievements(self, i:nextcord.Interaction):
		if not (i.guild and isinstance(i.user, nextcord.Member)):
			return

		components:list[dict[str, Any]] = [{"type": 10, "content": "# ACHIEVEMENTS\n-# 🟥 = Unachieved, 🟩 = Achieved"}]
		members = i.guild.member_count or 1
		for roleID, md in achievements.ROLES.items():
			if (role := i.guild.get_role(roleID)):
				components.extend([
					{
						"type": 14,
						"divider": True,
						"spacing": 1
					},
					{
						"type": 9,
						"components": [
							{
								"type": 10,
								"content": f"**{role.name}**\n-# {md.description}"
							}
						],
						"accessory": {
							"type": 2,
							"style": 4 - int(role in i.user.roles),
							"label": f"{len(role.members)} of {members} users have this role.",
							"custom_id": str(roleID) # unused
						}
					}
				])

		await i.send(components=[
			RawComponent(
				{
					"type": 17,
					"accent_color": 0xED4245,
					"components": components,
				}
			)
		])

	@nextcord.slash_command(description="Shows information about this custom bot.", integration_types=[0, 1], contexts=[0, 1, 2])
	async def about(self, i:nextcord.Interaction):
		commit = "?"
		if os.path.exists("data/commit.txt"):
			with open("data/commit.txt", "r") as f:
				commit = f.read()[:8]

		await i.send(embed=nextcord.Embed(
			color=0x674CE4,
			title=f"*`Account's rBot`* (Commit {commit})",
			description=
				"Account's rBot is a custom bot programmed for Account's Folder Server. It provides utilities, help stuff, and much more.\n"
				"[*Source Code*](https://github.com/NAEL2XD/accounts-bot) • [*Made by Nael2xd*](<https://nextcord.com/users/786639413282209802>)",
		))

	@nextcord.message_command("Warn AI Usage", guild_ids=[consts.GUILD_ID])
	async def warnAI(self, i:nextcord.Interaction, message:nextcord.Message):
		if not (isinstance(i.user, nextcord.Member) and self.bot.logsChannel):
			return

		await self.bot.logsChannel.send(
			"## ⚠️ Potential Usage of AI Reported!\n"
			f"**Reporter**: {i.user.mention}\n"
			f"**Message Link**: {message.jump_url}\n"
			"-# <@&1483900217945231481> <@&1188212983940255824>"
		)

		await message.reply(embed=nextcord.Embed(
			color=0xFF0040,
			title="Potential AI Use Found",
			description="An individual has reported this message for the usage of AI.\n"
						"This server has NO tolerance of any AI Generated Content (Rule 8) and has been alerted to staff.\n\n"
						"-# ***Repeated usage of AI will result in harsher punishments.***"
		))
	
		await i.send("Potential Reporting has been Logged.", ephemeral=True)

	@nextcord.message_command("Pin Message", guild_ids=[consts.GUILD_ID])
	async def pinMessage(self, i:nextcord.Interaction, message:nextcord.Message):
		try:
			assert i.channel and isinstance(i.user, nextcord.Member), "Not a valid channel or member"
			assert isinstance(i.channel, nextcord.Thread) and isinstance(i.channel.parent, nextcord.ForumChannel), "This command must be used inside a forum post"
			assert i.channel.category_id in consts.COMMUNITY_IDS, "This command must be used in the #COMMUNITY channel"
			assert i.channel.owner_id == i.user.id, "You do not own this forum post"
		except AssertionError as asrt:
			return await i.send(f"{asrt}!", ephemeral=True)

		await (message.unpin if message.pinned else message.pin)()
		await i.send("Done.", ephemeral=True)

	@nextcord.slash_command(name="tasks-fnf2any", description="Converts a Psych Engine JSON to another format.", integration_types=[0, 1], contexts=[0, 1, 2])
	@tasks.mode()
	async def tasks_fnf2any(
		self,
		i:nextcord.Interaction,
		chartformat:str = nextcord.SlashOption(
			description="The format supported to convert as.", 
			required=True,
			choices=["Add Yourself Singing.txt", "AYS Optimized.txt"]
		),
		url:str = nextcord.SlashOption(
			description="Path to URL of a compatible Psych Engine JSON (RAW ONLY!).", 
			required=False
		),
		file:nextcord.Attachment|None = nextcord.SlashOption(
			description="File to a compatible Psych Engine JSON. (high priority)", 
			required=False
		)
	):
		path = file.url if file is not None else url
		if not path:
			return await i.send("File or URL not Provided and therefore cannot be done.", ephemeral=True)
		return tasks.FNFConverter(self, i.user, chartformat, path)

	@nextcord.slash_command(name="tasks-badtranslate", description="Translates your text by a bunch of cycles from Google Translate. !! THIS IS SLOW !!", integration_types=[0, 1], contexts=[0, 1, 2])
	@tasks.mode()
	async def tasks_badtranslate(
		self,
		i:nextcord.Interaction,
		content:str = nextcord.SlashOption(
			description="The content to convert to Badly Translated text.", 
			required=True
		),
		cycles:int = nextcord.SlashOption(
			description="The amount to bad translate, default is 10", 
			required=False,
			default=10,
			min_value=1,
			max_value=100
		)
	):
		return tasks.BadTranslate(self, i.user, content, cycles)

	@nextcord.slash_command(description="Gets the counter for a specific method.", guild_ids=[consts.GUILD_ID])
	async def get_count(
		self,
		i:nextcord.Interaction,
		method:str = nextcord.SlashOption(
			description="Total Count of Basic or Hard?",
			required=True,
			choices=["BASIC", "HARD"]
		)
	):
		await i.send(str(self.bot.counts[method == "BASIC"][0]), ephemeral=True)

	@nextcord.slash_command(description="Gets the total votes for your account.", guild_ids=[consts.GUILD_ID])
	@cooldown(10)
	async def get_votes(
		self,
		i:nextcord.Interaction,
		member:nextcord.Member|None = nextcord.SlashOption(
			description="A member to get their voting stats.", 
			required=False
		)
	):
		g = self.bot.get_guild(consts.GUILD_ID)
		target = member or i.user
		if not (g and isinstance(target, nextcord.Member)):
			return

		m = self.bot.getDataFromMember(target).votes
		if not m:
			return await i.send((
				f"Hello there, you are receiving this because the bot did not get anything from {target.name}'s account.\n\n"
				"There are *2* ways you can populate this feature and get a better view:\n"
				"- Post any amazing content that can be registered for a voting system in #COMMUNITY, or\n"
				f"- Revote {target.name}'s already existing content in #COMMUNITY before 20/12/2026\n"
				"Thank you for your time. :)"
			))

		votes = 0
		bestsreply = []
		for best, (messageID, voteData) in enumerate(sorted(m.items(), key=lambda x: x[1].votes, reverse=True)):
			votes += voteData.votes
			if best < 5:
				bestsreply.append((
					f"**{best + 1}**. *{voteData.title or 'anonymous name'}* with **`{voteData.votes}`** votes. "
					f"[Visit this Post](https://discord.com/channels/{consts.GUILD_ID}/{voteData.channel}/{messageID})"
				))

		await i.send((
			f"# Hello, {target.name}.\nCurrently, {target.name} has a total of **{votes}** votes, and counting!\n\n"
			"Those are the All-Time Top 5 posts that has been registered:\n" +
			"\n".join(bestsreply)
		))

	@nextcord.slash_command(description="Collects information to see who is better than anyone else.", guild_ids=[consts.GUILD_ID])
	@cooldown(10)
	async def leaderboard(
		self,
		i:nextcord.Interaction,
		method:str = nextcord.SlashOption(
			description="What method to sort for leaderboard?",
			choices=list(sortings.keys())
		)
	):
		g = self.bot.get_guild(consts.GUILD_ID)
		if not g:
			return

		func = sortings[method]
		ranks = {member.name: func(data) for userID, data in self.bot.userDatabase.items() if (member := g.get_member(userID))}
		ranks = dict(sorted(ranks.items(), key=lambda x: x[1], reverse=True))

		out = []
		for rank, (name, count) in enumerate(ranks.items()):
			if rank > 9:
				break
			out.append(f"{rank + 1}. **`{name}`** with *`{count}`* {method.lower()}.")

		await i.send(f"# {method.upper()} RANKINGS:\n" + "\n".join(out))