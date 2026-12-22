.pragma library

// Format calendar descriptions for Qt StyledText and pick attachment icons.

function safeExternalUrl(url) {
    const trimmed = String(url || "").trim();
    if (!/^https?:\/\/\S+$/i.test(trimmed))
        return "";
    return trimmed;
}

function escapeHtml(text) {
    return String(text || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function decodeEntities(text) {
    return String(text || "")
        .replace(/&nbsp;/gi, " ")
        .replace(/&quot;/gi, "\"")
        .replace(/&#39;|&apos;/gi, "'")
        .replace(/&lt;/gi, "<")
        .replace(/&gt;/gi, ">")
        .replace(/&amp;/gi, "&");
}

function trimTrailingPunctuation(url) {
    let clean = url;
    let suffix = "";
    while (clean.length > 0) {
        const last = clean.charAt(clean.length - 1);
        if (last === "." || last === "," || last === ";" || last === ":" || last === "!" || last === "?") {
            suffix = last + suffix;
            clean = clean.slice(0, -1);
            continue;
        }
        if (last === ")" && (clean.split("(").length - 1) < (clean.split(")").length - 1)) {
            suffix = last + suffix;
            clean = clean.slice(0, -1);
            continue;
        }
        if (last === "]" && (clean.split("[").length - 1) < (clean.split("]").length - 1)) {
            suffix = last + suffix;
            clean = clean.slice(0, -1);
            continue;
        }
        break;
    }
    return { url: clean, suffix: suffix };
}

function linkifyPlainSegment(text) {
    const urlPattern = /https?:\/\/[^\s<>"']+/gi;
    let output = "";
    let lastIndex = 0;
    let match;
    while ((match = urlPattern.exec(text)) !== null) {
        if (match.index > lastIndex)
            output += escapeHtml(text.slice(lastIndex, match.index));
        const parts = trimTrailingPunctuation(match[0]);
        const href = safeExternalUrl(parts.url);
        if (href) {
            const escapedHref = escapeHtml(href);
            output += "<a href=\"" + escapedHref + "\">" + escapedHref + "</a>" + escapeHtml(parts.suffix);
        } else {
            output += escapeHtml(match[0]);
        }
        lastIndex = match.index + match[0].length;
    }
    if (lastIndex < text.length)
        output += escapeHtml(text.slice(lastIndex));
    return output.replace(/\n/g, "<br/>");
}

// Normalise Google Calendar plain text or simple HTML descriptions into safe
// Qt StyledText where every HTTP(S) link is clickable.
function formatDescriptionHtml(raw) {
    const source = String(raw || "").replace(/\r\n?/g, "\n");
    if (!source.trim())
        return "";

    const anchors = [];
    let working = source.replace(/<a\b[^>]*\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))[^>]*>([\s\S]*?)<\/a>/gi, function(_full, dq, sq, bare, inner) {
        const href = safeExternalUrl(decodeEntities(dq || sq || bare || ""));
        const strippedLabel = decodeEntities(String(inner || "").replace(/<[^>]+>/g, "")).trim();
        if (!href)
            return strippedLabel;
        const token = "\u0000BLOXLINK" + anchors.length + "\u0000";
        anchors.push({ href: href, label: strippedLabel || href });
        return token;
    });

    const hadHtml = /<\/?(?:html-blob|p|div|br|ul|ol|li|span|b|strong|i|em|u)\b[^>]*>/i.test(working);
    if (hadHtml) {
        working = working
            .replace(/<br\s*\/?>/gi, "\n")
            .replace(/<li\b[^>]*>/gi, "- ")
            .replace(/<\/(?:p|div|li)>/gi, "\n")
            .replace(/<\/?(?:html-blob|p|div|ul|ol|span|b|strong|i|em|u)\b[^>]*>/gi, "")
            .replace(/\n{3,}/g, "\n\n")
            .trim();
        working = decodeEntities(working);
    }

    if (!working.trim())
        return "";

    const parts = working.split(/(\u0000BLOXLINK\d+\u0000)/);
    let html = "";
    for (let i = 0; i < parts.length; ++i) {
        const part = parts[i];
        const placeholder = /^\u0000BLOXLINK(\d+)\u0000$/.exec(part);
        if (placeholder) {
            const anchor = anchors[Number(placeholder[1])];
            html += "<a href=\"" + escapeHtml(anchor.href) + "\">" + escapeHtml(anchor.label) + "</a>";
        } else if (part.length > 0) {
            html += linkifyPlainSegment(part);
        }
    }
    return html;
}

// Choose a bundled Phosphor file icon from the MIME type or file extension.
function attachmentIconName(mimeType, title) {
    const mime = String(mimeType || "").toLowerCase();
    const name = String(title || "").toLowerCase();
    if (mime === "image/png" || /\.png$/.test(name))
        return "file-png";
    if (mime === "image/jpeg" || /\.jpe?g$/.test(name))
        return "file-jpg";
    if (mime === "image/svg+xml" || /\.svg$/.test(name))
        return "file-svg";
    if (mime.indexOf("image/") === 0 || /\.(?:webp|gif|bmp|heic|avif)$/.test(name))
        return "file-image";
    if (mime === "application/pdf" || /\.pdf$/.test(name))
        return "file-pdf";
    if (mime === "application/vnd.google-apps.document" || mime.indexOf("word") >= 0 || /\.docx?$/.test(name))
        return "file-doc";
    if (mime === "application/vnd.google-apps.spreadsheet" || mime.indexOf("spreadsheet") >= 0 || mime.indexOf("excel") >= 0 || /\.xlsx?$/.test(name))
        return "file-xls";
    if (mime === "application/vnd.google-apps.presentation" || mime.indexOf("presentation") >= 0 || mime.indexOf("powerpoint") >= 0 || /\.pptx?$/.test(name))
        return "file-ppt";
    if (mime === "text/csv" || /\.csv$/.test(name))
        return "file-csv";
    if (mime.indexOf("video/") === 0 || /\.(?:mp4|mkv|webm|mov)$/.test(name))
        return "file-video";
    if (mime.indexOf("audio/") === 0 || /\.(?:mp3|wav|flac|ogg|m4a)$/.test(name))
        return "file-audio";
    if (mime.indexOf("zip") >= 0 || mime.indexOf("archive") >= 0 || mime.indexOf("compressed") >= 0 || /\.(?:zip|tar|gz|7z|rar)$/.test(name))
        return "file-archive";
    if (mime === "text/markdown" || /\.md$/.test(name))
        return "file-md";
    if (mime.indexOf("text/") === 0 || /\.txt$/.test(name))
        return "file-text";
    return "file";
}
