<?php
declare(strict_types=1);

function trainingNumber(mixed $v): mixed {
    return (is_int($v) || is_float($v))
        && is_finite((float)$v)
        && $v >= 0
        && $v <= 1e12 ? $v : null;
}

function decodeTrainingSnapshot(string $raw, int $now): array {
    $unavailable = ['available'=>false];

    try {
        if (strlen($raw)>1048576) return $unavailable;

        $raw = rtrim($raw, "\r\n");

        if (preg_match(
            '/\A\{"payload":(\{.*\}),"schema_version":1,"sha256":"([0-9a-f]{64})"\}\z/sD',
            $raw,
            $matches
        ) !== 1) return $unavailable;

        if (!hash_equals(
            $matches[2],
            hash('sha256',$matches[1])
        )) return $unavailable;

        $d = json_decode($raw,true,32,JSON_THROW_ON_ERROR);
        $p = $d['payload'] ?? null;

        if (($d['schema_version'] ?? null)!==1
            || !is_array($p)
            || ($p['schema_version'] ?? null)!==1
            || ($p['training_authority'] ?? null)!==false
            || !is_int($p['generated_unix'] ?? null))
            return $unavailable;

        $age = $now-$p['generated_unix'];
        if ($age<0 || $age>30) return $unavailable;

        $o = $p['observation'] ?? null;
        if (!is_array($o)) return $unavailable;

        $states = [
            'HISTORICAL','UNKNOWN','UNVERIFIED',
            'PROCESS_VERIFIED_METRICS_UNCONFIRMED',
            'RUNNING_OBSERVED'
        ];

        $state = $o['state'] ?? null;
        if (!in_array($state,$states,true))
            return $unavailable;

        $live = $o['live'] ?? null;
        if (!is_bool($live)
            || $live!==($state==='RUNNING_OBSERVED'))
            return $unavailable;

        $run = $o['run_id'] ?? '';
        if (!is_string($run)
            || preg_match('/\A[a-zA-Z0-9_-]{1,80}\z/',$run)!==1)
            return $unavailable;

        if ($live && (
            ($o['source_verified'] ?? null)!==true
            || ($o['process_verified'] ?? null)!==true
            || ($o['metrics']['temporal_verified'] ?? null)!==true
            || ($o['metrics']['metrics_fresh'] ?? null)!==true
        )) return $unavailable;

        $out = [
            'available'=>true,
            'age_seconds'=>$age,
            'generated_unix'=>$p['generated_unix'],
            'run_id'=>$run,
            'state'=>$state,
            'live'=>$live,
            'training_authority'=>false
        ];

        $m = ($live || $state==='HISTORICAL')
            ? ($o['metrics'] ?? []) : [];

        foreach ([
            'optimizer_steps','exposure_tokens',
            'max_optimizer_steps','max_exposure_tokens',
            'step_budget_percent','token_budget_percent',
            'elapsed_seconds'
        ] as $key)
            $out[$key]=trainingNumber($m[$key] ?? null);

        foreach ([
            'train_loss','learning_rate',
            'preclip_gradient_norm'
        ] as $key)
            $out[$key]=trainingNumber(
                $m['last_training'][$key] ?? null
            );

        $out['validation_loss']=trainingNumber(
            $m['last_validation']['validation_loss'] ?? null
        );

        foreach ([
            'tokens_per_second','steps_per_second',
            'seconds_per_step','eta_seconds'
        ] as $key)
            $out[$key]=$live
                ? trainingNumber($p['rates'][$key] ?? null)
                : null;

        return $out;

    } catch (Throwable $e) {
        return $unavailable;
    }
}

function collectTrainingMetrics(): array {
    $path='/var/lib/kuzai-train-export/snapshot.json';

    try {
        $directory=dirname($path);
        clearstatcache(true,$directory);
        $parent=@lstat($directory);

        if ($parent===false
            || ($parent['mode'] & 0170000)!==0040000
            || $parent['uid']!==0
            || ($parent['mode'] & 0022)!==0)
            return ['available'=>false];

        clearstatcache(true,$path);
        $s=@lstat($path);

        if ($s===false
            || ($s['mode'] & 0170000)!==0100000
            || $s['uid']!==0
            || ($s['mode'] & 0022)!==0)
            return ['available'=>false];

        $raw=@file_get_contents($path,false,null,0,1048577);

        if ($raw===false) return ['available'=>false];

        return decodeTrainingSnapshot($raw,time());

    } catch (Throwable $e) {
        return ['available'=>false];
    }
}
