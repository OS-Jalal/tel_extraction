
# Telegram Channel Message Extractor

This script allows you to extract messages and media from a private or public Telegram channel and save them to your Google Drive. It also downloads any media attached to the messages, such as images, videos, and documents.

## Prerequisites

Before running this script, ensure you have the following:

1. **Python 3.x**: This script is designed to run on Python 3.x environments.
2. **Required Libraries**:
   - `telethon`: To interact with Telegram API and extract messages.
   - `PySocks`: To use the V2Ray proxy if necessary.
   - `google.colab`: For integrating with Google Drive to store the extracted messages.
   
Install the required libraries by running the following commands:

```bash
pip install telethon PySocks
```

3. **Telegram API ID and API Hash**: You need to obtain these credentials from [Telegram's developer portal](https://my.telegram.org/apps).
4. **Phone Number**: The phone number you use for Telegram (including country code).

## Setup and Usage

### 1. Install Dependencies
Start by installing the required libraries by running the following command in your Colab environment:

```bash
pip install telethon PySocks
```

### 2. Mount Google Drive
The script uses Google Drive to store the extracted messages and media. To enable this functionality, run the following code to mount Google Drive:

```python
from google.colab import drive
drive.mount('/content/drive')
```

### 3. Enter Your Credentials
The script will ask for the following credentials:
- **API ID**: Obtain this from [Telegram's developer portal](https://my.telegram.org/apps).
- **API Hash**: Also from the [Telegram's developer portal](https://my.telegram.org/apps).
- **Phone Number**: Your registered phone number (including country code).

### 4. Run the Script

Once your credentials are entered, the script will begin extracting messages and media from the specified Telegram channel. The output will be saved in your Google Drive.

To start the extraction process, run the following code:

```python
await main()
```

### 5. Proxy Configuration (Optional)
If you're using a proxy (e.g., V2Ray), you can configure it by setting the proxy-related variables. Here’s how to enable and configure the proxy:

```python
USE_PROXY = True
PROXY_HOST = '127.0.0.1'
PROXY_PORT = 10808
```

### 6. File Output

After the extraction is complete, a text file containing all the messages and media information will be saved to Google Drive. Additionally, you can download the file directly from the Colab environment.

The output file will be named based on the channel's name and timestamp. You will see the following output:

```
✅ Message extraction completed successfully!
📄 Output file: telegram_messages_channelname_20230501_103010.txt
```

## Troubleshooting

- **Private Channel Access**: Ensure that you have access to the private channel and have the appropriate permissions to view its messages.
- **Proxy Errors**: If using a proxy, make sure that your proxy is correctly configured and that V2Ray is running.
- **Rate Limiting**: Telegram may impose rate limits if too many requests are made in a short time. If you encounter a `FloodWaitError`, you may need to wait before attempting to extract messages again.

## Example

Here’s a brief walkthrough of the script:

1. **Run the script** in a Colab notebook.
2. **Enter your credentials** when prompted (API ID, API Hash, Phone Number).
3. **Input the channel username/link/ID** when asked.
4. The script will begin extracting messages and media.
5. After completion, the file will be available for download directly in Colab, and the messages will be saved to your Google Drive.

## Resources

- [Telethon Documentation](https://docs.telethon.dev/)
- [Google Colab](https://colab.research.google.com/)
- [Telegram Developer Portal](https://my.telegram.org/apps)

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
