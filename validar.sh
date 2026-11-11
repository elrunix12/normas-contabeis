#!/usr/bin/env bash
# validar.sh — Compara o site antes/depois do último commit.
# Uso: chmod +x validar.sh && ./validar.sh > relatorio.txt
# Depois cola o conteúdo de relatorio.txt no chat.

set -u

echo "=== Validação pós-correções Gemini ==="
echo "Data: $(date)"
echo

# --- 1. Estado do repositório ---
echo "=== 1. Estado do repositório ==="
git log --oneline -1
echo "Arquivos modificados não commitados:"
git status --short | head -20
echo

# --- 2. Build ---
echo "=== 2. Build completo ==="
if python pipeline.py build 2>&1 | tee /tmp/build-validar.log | tail -3; then
    TRACEBACKS=$(grep -c Traceback /tmp/build-validar.log 2>/dev/null || echo "0")
    echo "Tracebacks: $TRACEBACKS"
else
    echo "⚠  BUILD FALHOU — ver /tmp/build-validar.log"
fi
echo

# --- 3. Diff de tamanhos ---
echo "=== 3. Tamanhos por norma (HEAD vs agora) ==="
printf "%-32s %10s %10s %10s %8s\n" "Norma" "Antes" "Depois" "Δ" "Δ%"
printf "%-32s %10s %10s %10s %8s\n" "-----" "-----" "------" "---" "---"
TOTAL_ANTES=0
TOTAL_DEPOIS=0
for f in site/normas/*/index.html; do
    slug=$(basename "$(dirname "$f")")
    antes=$(git show "HEAD:$f" 2>/dev/null | wc -c)
    depois=$(wc -c < "$f")
    delta=$((depois - antes))
    if [ "$antes" -gt 0 ]; then
        pct=$(awk "BEGIN{printf \"%.1f\", ($delta/$antes)*100}")
    else
        pct="N/A"
    fi
    TOTAL_ANTES=$((TOTAL_ANTES + antes))
    TOTAL_DEPOIS=$((TOTAL_DEPOIS + depois))
    printf "%-32s %10d %10d %+10d %7s%%\n" "$slug" "$antes" "$depois" "$delta" "$pct"
done
echo
echo "Total antes:  $TOTAL_ANTES bytes"
echo "Total depois: $TOTAL_DEPOIS bytes"
echo "Δ total:      $((TOTAL_DEPOIS - TOTAL_ANTES)) bytes"
echo

# --- 4. Sanidade ---
echo "=== 4. Verificações de sanidade ==="
FALSOS_4=$(grep -o 'id="item-[0-9]\{4,\}"' site/normas/*/index.html 2>/dev/null | wc -l)
FALSOS_20XX=$(grep -o 'id="item-20[0-9][0-9]"' site/normas/*/index.html 2>/dev/null | wc -l)
echo "Falsos positivos de item (4+ dígitos): $FALSOS_4 (esperado: 0)"
echo "Falsos positivos tipo item-20XX:     $FALSOS_20XX (esperado: 0)"

TRADOS45=$(grep -c '0&gt;' site/normas/nbc-tg-45/index.html 2>/dev/null || echo "0")
TRADOS15=$(grep -c '0&gt;' site/normas/nbc-tg-15/index.html 2>/dev/null || echo "0")
TRADOS37=$(grep -c '0&gt;' site/normas/nbc-tg-37/index.html 2>/dev/null || echo "0")
echo "Trados TG-45: $TRADOS45 (esperado: 0)"
echo "Trados TG-15: $TRADOS15 (esperado: 0)"
echo "Trados TG-37: $TRADOS37 (esperado: 0)"
echo

# --- 5. Links intra-norma ---
echo "=== 5. Links intra-norma vs referências ==="
printf "%-32s %8s %8s %8s %8s\n" "Norma" "Itens" "Links" "Refs" "AntItens"
printf "%-32s %8s %8s %8s %8s\n" "-----" "-----" "-----" "----" "--------"
for f in site/normas/*/index.html; do
    slug=$(basename "$(dirname "$f")")
    itens=$(grep -o 'id="item-[^"]*"' "$f" 2>/dev/null | wc -l)
    links=$(grep -o 'href="#item-[^"]*"' "$f" 2>/dev/null | wc -l)
    refs=$(grep -oE 'ver (o )?item|conforme (o )?item|no item' "$f" 2>/dev/null | wc -l)
    ant_itens=$(git show "HEAD:$f" 2>/dev/null | grep -o 'id="item-[^"]*"' | wc -l)
    printf "%-32s %8d %8d %8d %8d\n" "$slug" "$itens" "$links" "$refs" "$ant_itens"
done
echo

# --- 6. Amostras de diff ---
echo "=== 6. Diff amostral ==="
for slug in nbc-tg-6 nbc-tg-25 nbc-tg-45 nbc-tg-48; do
    echo
    echo "--- $slug ---"
    git diff "site/normas/$slug/index.html" 2>/dev/null | head -40
done
echo

# --- 7. Performance ---
echo "=== 7. Performance (TG-48) ==="
/usr/bin/time -f "Tempo: %e segundos" python pipeline.py build nbc-tg-48 2>&1 | tail -2
echo

echo "=== Fim do relatório ==="