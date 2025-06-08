import os
import asyncio
from telethon.sync import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.tl.types import MessageMediaPhoto, MessageMediaVideo

api_id = ''
api_hash = ''
channel_username = ''

text_file = 'msg.txt'
media_folder = 'media'

if not os.path.exists(media_folder):
    os.makedirs(media_folder)

async def download_media(message, media_folder):
    try:
        if isinstance(message.media, MessageMediaPhoto):
            return await message.download_media(file=media_folder)
        if isinstance(message.media, MessageMediaVideo):
            return await message.download_media(file=media_folder)
    except Exception as e:
        return None

async def extract_messages(client, channel_username, text_file, media_folder):
    messages = []
    async for message in client.iter_messages(channel_username, limit=1000):
        if message.text:
            messages.append({'sender_id': message.sender_id, 'date': message.date.strftime('%Y-%m-%d %H:%M:%S'), 'text': message.text})
        
        media_message = await download_media(message, media_folder)
        if media_message:
            messages.append({'media': f"Media saved: {media_message}"})

    return messages

def save_to_file(messages, text_file):
    with open(text_file, 'a', encoding='utf-8') as f:
        for msg in messages:
            if 'text' in msg:
                f.write(f"From: {msg['sender_id']} | Date: {msg['date']} | Message: {msg['text']}\n\n")
            if 'media' in msg:
                f.write(f"{msg['media']}\n\n")

async def main():
    async with TelegramClient('anon', api_id, api_hash) as client:
        try:
            channel = await client.get_entity(channel_username)
            messages = await extract_messages(client, channel_username, text_file, media_folder)
            save_to_file(messages, text_file)
            print(f"Saved {len(messages)} items.")
        except SessionPasswordNeededError:
            print("Two-step verification enabled.")
        except Exception as e:
            print(f"Error: {e}")

loop = asyncio.get_event_loop()
loop.run_until_complete(main())