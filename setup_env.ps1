$secure = Read-Host -AsSecureString "Enter MySQL root password"
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)

try {
    $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr)
    $chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    $secret = -join (1..64 | ForEach-Object { $chars[(Get-Random -Minimum 0 -Maximum $chars.Length)] })

    $lines = @(
        "MYSQL_HOST=127.0.0.1",
        "MYSQL_PORT=3306",
        "MYSQL_USER=root",
        "MYSQL_PASSWORD=$plain",
        "MYSQL_DATABASE=campus_hiring",
        "FLASK_SECRET_KEY=$secret",
        "UPLOAD_FOLDER=uploads"
    )

    Set-Content -LiteralPath ".env" -Value $lines -Encoding ASCII
    Write-Host ".env created. MYSQL_PASSWORD was not printed."
}
finally {
    if ($bstr -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}
