FROM python:3.10-slim

#install dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    wget unzip curl gnupg ca-certificates \
    fonts-liberation libnss3 libxss1 libasound2 libatk-bridge2.0-0 libcups2 libgtk-3-0 \
    xdg-utils && \
    rm -rf /var/lib/apt/lists/*

#install specific version of Chrome (137.0.7151.119) from Google's apt repository, so
#the package's GPG signature is verified by apt rather than trusting a bare .deb
#download over HTTPS
RUN wget -qO- https://dl.google.com/linux/linux_signing_key.pub | gpg --dearmor > /usr/share/keyrings/google-chrome.gpg && \
    echo "deb [arch=amd64 signed-by=/usr/share/keyrings/google-chrome.gpg] https://dl.google.com/linux/chrome/deb/ stable main" > /etc/apt/sources.list.d/google-chrome.list && \
    apt-get update && \
    apt-get install -y --no-install-recommends google-chrome-stable=137.0.7151.119-1 && \
    rm -rf /var/lib/apt/lists/*

#install matching ChromeDriver; Google publishes no checksums for Chrome-for-Testing
#artifacts, so at minimum verify the downloaded binary reports the exact pinned
#version, failing the build on any mismatch
RUN set -ex && \
    DRIVER_VERSION=137.0.7151.119 && \
    wget -O /tmp/chromedriver.zip "https://edgedl.me.gvt1.com/edgedl/chrome/chrome-for-testing/${DRIVER_VERSION}/linux64/chromedriver-linux64.zip" && \
    unzip /tmp/chromedriver.zip -d /tmp/ && \
    mv /tmp/chromedriver-linux64/chromedriver /usr/local/bin/chromedriver && \
    chmod +x /usr/local/bin/chromedriver && \
    DOWNLOADED_VERSION="$(chromedriver --version | awk '{print $2}')" && \
    test "$DOWNLOADED_VERSION" = "$DRIVER_VERSION" && \
    rm -rf /tmp/chromedriver.zip /tmp/chromedriver-linux64

#copy requirements.txt to working directory
COPY iso3166_check_for_updates/requirements.txt .

#install Python dependencies
RUN pip install --no-cache-dir selenium -r requirements.txt

#copy repo into container, owned by an unprivileged user (the app writes its archive folder here);
#build context is the repo root so the app lives in a subfolder
RUN useradd --create-home appuser
COPY --chown=appuser . /app
WORKDIR /app/iso3166_check_for_updates
USER appuser

#export port 8080 to html traffic
EXPOSE 8080

#serve with gunicorn rather than Flask's dev server; one worker as each request runs a long scrape
CMD exec gunicorn --bind :${PORT:-8080} --workers 1 --threads 1 --timeout 0 check_for_updates:app
