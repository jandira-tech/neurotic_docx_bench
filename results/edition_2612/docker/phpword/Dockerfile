# PHPWord 1.4.0 (github.com/PHPOffice/PHPWord) DOCX -> PDF lanes: PHP 8.4 CLI (Debian bookworm, arm64) with the
# extensions PHPWord's composer.json requires (dom, gd, zip, json, xml) and the three PDF renderers its docs list
# (writers.md "Specify the PDF Renderer"), each at its newest release PHPWord 1.4.0's constraints accept:
# dompdf 3.1.6, mpdf 8.3.2, tecnickcom/tcpdf 6.11.4 (PHPWord pins ^6.5; TCPDF 7 is a separate rewrite).
# Built with network; run with --network none (convert.sh). Build:
#   docker build -t ndb/phpword:1.4.0 results/edition_2612/docker/phpword
FROM php:8.4.28-cli-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends libzip-dev libpng-dev libjpeg62-turbo-dev libfreetype6-dev unzip \
 && docker-php-ext-configure gd --with-freetype --with-jpeg \
 && docker-php-ext-install -j2 gd zip \
 && rm -rf /var/lib/apt/lists/*
COPY --from=composer:2.11.3 /usr/bin/composer /usr/bin/composer
WORKDIR /app
RUN composer require --no-interaction --no-progress --prefer-dist --update-no-dev \
      phpoffice/phpword:1.4.0 dompdf/dompdf:3.1.6 mpdf/mpdf:8.3.2 tecnickcom/tcpdf:6.11.4 \
 && composer show --locked > /app/versions.txt
COPY convert.php /app/convert.php
# no php.ini ships in the image: the CLI default memory_limit (128M) is raised for large documents
RUN echo 'memory_limit = 4096M' > /usr/local/etc/php/conf.d/ndb.ini
