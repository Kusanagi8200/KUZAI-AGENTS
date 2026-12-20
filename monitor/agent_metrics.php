<?php
declare(strict_types=1);
function collectAgentMetrics(): array {
    $path = '/var/lib/kuzai-monitor-export/snapshot.json';
    try {
        $raw = @file_get_contents($path, false, null, 0, 2097153);
        if ($raw === false || strlen($raw) > 2097152) return ['available'=>false];
        $data = json_decode($raw, true, 32, JSON_THROW_ON_ERROR);
        if (($data['schema_version'] ?? null) !== 1 || !is_array($data['tasks'] ?? null)) return ['available'=>false];
        $age = microtime(true)*1000 - ($data['generated_ms'] ?? 0);
        if ($age < 0 || $age > 30000) return ['available'=>false];
        return ['available'=>true, 'snapshot'=>$data];
    } catch (Throwable $e) { return ['available'=>false]; }
}
