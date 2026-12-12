<?php
/**
 * Print Assist Guide — contact form handler.
 *
 * Receives the form on /contact/ and emails it to the publisher's mailbox.
 * It stores nothing except a short-lived counter used to limit spam:
 *   - a honeypot field ("website") that people never see; bots fill it in
 *   - at most MAX_PER_HOUR messages per visitor per hour, counted against a
 *     salted hash of the visitor's IP address (the address itself is not kept)
 *
 * The addresses and limits below are written by tools/build.py from
 * tools/site_config.py, so this file and the Privacy Policy always agree.
 */

declare(strict_types=1);

const TO_ADDRESS   = '{{CONTACT_EMAIL}}';
const FROM_ADDRESS = '{{CONTACT_EMAIL}}';
const SITE_NAME    = '{{BRAND}}';
const MAX_PER_HOUR = {{FORM_MAX_PER_HOUR}};
const WINDOW_SECONDS = 3600;

const PAGE_FORM  = '/contact/';
const PAGE_SENT  = '/contact/thanks/';
const PAGE_ERROR = '/contact/not-sent/';

function go(string $path): void
{
    header('Location: ' . $path, true, 303);
    exit;
}

/** One line of plain text: no control characters, trimmed, limited in length. */
function clean_line(string $value, int $max): string
{
    $value = preg_replace('/[\x00-\x1F\x7F]+/u', ' ', $value) ?? '';
    return mb_substr(trim($value), 0, $max);
}

/** Free text: line breaks kept, other control characters removed. */
function clean_text(string $value, int $max): string
{
    $value = str_replace(["\r\n", "\r"], "\n", $value);
    $value = preg_replace('/[\x00-\x09\x0B-\x1F\x7F]+/u', ' ', $value) ?? '';
    return mb_substr(trim($value), 0, $max);
}

/** A random value kept on the server so IP hashes cannot be reversed by guessing. */
function rate_salt(string $dir): string
{
    $file = $dir . '/pag_rl_salt';
    $salt = @file_get_contents($file);
    if (!is_string($salt) || strlen($salt) < 16) {
        $salt = bin2hex(random_bytes(16));
        @file_put_contents($file, $salt, LOCK_EX);
        @chmod($file, 0600);
    }
    return $salt;
}

/** Returns true while this visitor is under the hourly limit, and counts the attempt. */
function under_rate_limit(): bool
{
    $dir = rtrim(sys_get_temp_dir(), '/\\');
    if (!is_dir($dir) || !is_writable($dir)) {
        return true; // cannot count here; the honeypot still applies
    }

    // Remove counters older than one hour.
    foreach (glob($dir . '/pag_rl_c_*') ?: [] as $old) {
        if (is_file($old) && (time() - (int) filemtime($old)) > WINDOW_SECONDS) {
            @unlink($old);
        }
    }

    $ip = (string) ($_SERVER['REMOTE_ADDR'] ?? 'unknown');
    $file = $dir . '/pag_rl_c_' . hash('sha256', rate_salt($dir) . '|' . $ip);

    $count = 0;
    if (is_file($file) && (time() - (int) filemtime($file)) <= WINDOW_SECONDS) {
        $count = (int) @file_get_contents($file);
    } else {
        @unlink($file); // start a new one-hour window
    }
    if ($count >= MAX_PER_HOUR) {
        return false;
    }

    $created = is_file($file) ? (int) filemtime($file) : time();
    @file_put_contents($file, (string) ($count + 1), LOCK_EX);
    @touch($file, $created); // keep the start of the window, so it ends after one hour
    return true;
}

// --------------------------------------------------------------------------

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    go(PAGE_FORM);
}

// Honeypot: real visitors never see or fill this field.
if (trim((string) ($_POST['website'] ?? '')) !== '') {
    go(PAGE_SENT);
}

$topic   = (($_POST['topic'] ?? '') === 'error') ? 'Error report' : 'Guide suggestion';
$name    = clean_line((string) ($_POST['name'] ?? ''), 80);
$email   = clean_line((string) ($_POST['email'] ?? ''), 120);
$guide   = clean_line((string) ($_POST['guide'] ?? ''), 200);
$message = clean_text((string) ($_POST['message'] ?? ''), 4000);

if ($message === '' || mb_strlen($message) < 5) {
    go(PAGE_ERROR);
}
if ($email !== '' && filter_var($email, FILTER_VALIDATE_EMAIL) === false) {
    $email = '';
}
if (!under_rate_limit()) {
    go(PAGE_ERROR);
}

$body = "A message from the " . SITE_NAME . " contact form.\n\n"
    . "Topic:   " . $topic . "\n"
    . "Name:    " . ($name !== '' ? $name : '(not given)') . "\n"
    . "Email:   " . ($email !== '' ? $email : '(not given)') . "\n"
    . "Guide:   " . ($guide !== '' ? $guide : '(not given)') . "\n\n"
    . "Message:\n" . $message . "\n\n"
    . "--\n"
    . "Reminder: the Privacy Policy says messages are used only to improve the\n"
    . "guides and are deleted within {{MESSAGE_RETENTION_MONTHS}} months. Do not reply with individual printer help.\n";

$headers = [
    'From: ' . SITE_NAME . ' <' . FROM_ADDRESS . '>',
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=UTF-8',
    'Content-Transfer-Encoding: 8bit',
];
if ($email !== '') {
    $headers[] = 'Reply-To: ' . $email;
}

$sent = mail(TO_ADDRESS, '[' . SITE_NAME . '] ' . $topic, $body, implode("\r\n", $headers));

go($sent ? PAGE_SENT : PAGE_ERROR);
