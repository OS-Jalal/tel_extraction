#install this library
#pip install telethon PySocks

import os
import asyncio
import json
from datetime import datetime
from telethon import TelegramClient, errors
from telethon.tl.types import Channel, Chat, User
import socks
from google.colab import files, drive

# Mount Google Drive to Colab
drive.mount('/content/drive')

# Configuration
API_ID = None
API_HASH = None
PHONE_NUMBER = None
SESSION_NAME = 'telegram_session'

# V2Ray proxy configuration
# USE_PROXY = False
# PROXY_HOST = '127.0.0.1'
# PROXY_PORT = 10808

MEDIA_FOLDER = '/content/drive/MyDrive/telegram_media/'

# Create the media folder in Google Drive if it doesn't exist
if not os.path.exists(MEDIA_FOLDER):
    os.makedirs(MEDIA_FOLDER)

# Function to get user credentials from input
def get_user_credentials():
    """Get API credentials and phone number from user input."""
    global API_ID, API_HASH, PHONE_NUMBER
    
    print("=== Telegram Channel Message Extractor ===")
    print("This script is configured to use V2Ray proxy on 127.0.0.1:10808")
    print("Make sure your V2Ray is running before proceeding.\n")
    print("To use this script, you need:")
    print("1. API ID and API Hash from https://my.telegram.org/apps")
    print("2. Your phone number registered with Telegram")
    print("3. Access to the private channel you want to extract from")
    
    try:
        API_ID = int(input("Enter your API ID: ").strip())
        API_HASH = input("Enter your API Hash: ").strip()
        PHONE_NUMBER = input("Enter your phone number (with country code, e.g., +1234567890): ").strip()
        
        if not API_ID or not API_HASH or not PHONE_NUMBER:
            raise ValueError("All fields are required")
            
    except ValueError as e:
        print(f"Error: Invalid input - {e}")
        return False
    
    return True

# Function to format messages
def format_message(message):
    """Format a message object into a readable string."""
    sender_id = getattr(message.sender, 'id', 'Unknown') if message.sender else 'Channel'
    sender_name = 'Unknown'
    
    if message.sender:
        if hasattr(message.sender, 'first_name'):
            sender_name = message.sender.first_name or ''
            if hasattr(message.sender, 'last_name') and message.sender.last_name:
                sender_name += f" {message.sender.last_name}"
        elif hasattr(message.sender, 'title'):
            sender_name = message.sender.title
        elif hasattr(message.sender, 'username'):
            sender_name = message.sender.username
    
    timestamp = message.date.strftime("%Y-%m-%d %H:%M:%S UTC") if message.date else "Unknown"
    content = message.message or "[No text content]"
    
    if message.media:
        media_type = type(message.media).__name__
        content += f" [Media: {media_type}]"
    
    if message.forward:
        content = f"[Forwarded] {content}"
    
    if message.reply_to:
        content = f"[Reply] {content}"
    
    return f"[{timestamp}] {sender_name} (ID: {sender_id}): {content}"

# Async function to get channel entity
async def get_channel_entity(client, channel_input):
    """Get channel entity from username or invite link."""
    try:
        entity = await client.get_entity(channel_input)
        return entity
    except errors.InviteHashExpiredError:
        print("Error: The invite link has expired.")
        return None
    except errors.InviteHashInvalidError:
        print("Error: The invite link is invalid.")
        return None
    except errors.UsernameNotOccupiedError:
        print("Error: The username doesn't exist.")
        return None
    except errors.UsernameInvalidError:
        print("Error: The username format is invalid.")
        return None
    except Exception as e:
        print(f"Error accessing channel: {e}")
        return None

# Async function to extract messages and download media
async def extract_messages(client, channel_entity, output_file):
    """Extract all messages from the channel and download media."""
    try:
        print(f"Starting message extraction from: {channel_entity.title}")
        print(f"Channel ID: {channel_entity.id}")
        print("This may take a while depending on the number of messages...\n")
        
        message_count = 0
        error_count = 0
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(f"=== Messages from {channel_entity.title} ===\n")
            f.write(f"Channel ID: {channel_entity.id}\n")
            f.write(f"Extraction Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("="*50 + "\n\n")
            
            async for message in client.iter_messages(channel_entity):
                try:
                    # Format and save message content
                    formatted_message = format_message(message)
                    f.write(formatted_message + "\n")
                    message_count += 1
                    
                    # Download media if available
                    if message.media:
                        media_path = await client.download_media(message.media, MEDIA_FOLDER)
                        print(f"Media downloaded to {media_path}")
                    
                    if message_count % 100 == 0:
                        print(f"Extracted {message_count} messages...")
                        
                except Exception as e:
                    error_count += 1
                    print(f"Error processing message {message_count + 1}: {e}")
                    continue
        
        print(f"\nExtraction completed!")
        print(f"Total messages extracted: {message_count}")
        if error_count > 0:
            print(f"Errors encountered: {error_count}")
        print(f"Messages saved to: {output_file}")
        
        return True
        
    except errors.ChatAdminRequiredError:
        print("Error: Admin rights required to access this channel.")
        return False
    except errors.ChannelPrivateError:
        print("Error: You don't have permission to access this private channel.")
        return False
    except errors.FloodWaitError as e:
        print(f"Error: Rate limited. Please wait {e.seconds} seconds before trying again.")
        return False
    except Exception as e:
        print(f"Error during message extraction: {e}")
        return False

# Main async function to orchestrate the process
async def main():
    """Main function to orchestrate the message extraction process."""
    if not get_user_credentials():
        return
    
    # Set up the proxy (can be omitted if you're not using it)
    proxy = None
    
    # Create the Telegram client
    client = TelegramClient(
        SESSION_NAME, 
        API_ID, 
        API_HASH, 
        proxy=proxy,
        connection_retries=3,
        timeout=30,
        retry_delay=5
    )
    
    try:
        await client.start(phone=PHONE_NUMBER)
        print("✅ Successfully connected and authenticated!")
        
        print("\nEnter the channel information:")
        channel_input = input("\nEnter channel username/link/ID: ").strip()
        
        if not channel_input:
            print("Error: Channel input cannot be empty.")
            return
        
        channel_entity = await get_channel_entity(client, channel_input)
        
        if not channel_entity:
            return
        
        if not isinstance(channel_entity, (Channel, Chat)):
            print("Error: The provided input is not a channel or group.")
            return
        
        try:
            async for message in client.iter_messages(channel_entity, limit=1):
                break
        except errors.ChannelPrivateError:
            print("Error: You don't have access to this private channel.")
            return
        except Exception as e:
            print(f"Error verifying channel access: {e}")
            return
        
        # Generate output filename
        safe_channel_name = "".join(c for c in channel_entity.title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"telegram_messages_{safe_channel_name}_{timestamp}.txt"
        
        # Extract messages
        success = await extract_messages(client, channel_entity, output_file)
        
        if success:
            print(f"\n✅ Message extraction completed successfully!")
            print(f"📄 Output file: {output_file}")
            
            # Trigger the download of the message file in Colab
            files.download(output_file)  # This triggers the download of the file
            
        else:
            print("\n❌ Message extraction failed.")
            
    except errors.PhoneNumberInvalidError:
        print("Error: Invalid phone number format.")
    except errors.PhoneCodeInvalidError:
        print("Error: Invalid verification code.")
    except Exception as e:
        print(f"Unexpected error: {e}")
    finally:
        try:
            await client.disconnect()
            print("\nDisconnected from Telegram.")
        except:
            pass

#if u want run this code in Google Colab
await main()
