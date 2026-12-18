# Resumo da geração

## Medidas usadas (cm)

- cintura: 86
- peito: 100
- ombros: 46
- pescoco: 39
- costas: 47
- altura_peito: 27
- prof_cintura: 0
- prof_peito: 0
- folga: 2.0
- emblema_x: 4.0
- lado: direito

## O que comprar / cortar

- **Fita do cinto (5 cm de largura):** 88.6 cm + ~10 cm de sobra p/ velcro = **98.6 cm**
- **Fita da bandoleira (3.2 cm):** trechos A(ombro dir.) 46.5 | B(colar/ombro esq.) 62.0 | C(costas↓) 31.4 | D(frente↓) 26.8 → total **186.7 cm** (inclui 12 cm p/ as pontas passarem por baixo do cinto e 8 cm de costura)

## Lista de impressão

| Arquivo | Qtd | Obs |
|---|---|---|
| CYCLOPS_97_CINTO/CINTO_BOLSO_RETO.stl | 16 | amarelo – costas planas, imprime sem suporte |
| CYCLOPS_97_CINTO/ALTERNATIVA_CURVA/CINTO_BOLSO_CURVO_01..08.stl | 2 | cada arquivo ×2 (lado direito e esquerdo); seguem a curva exata, exigem suporte |
| CYCLOPS_97_CINTO/CINTO_FIVELA_BASE_amarelo.stl | 1 | cola/encaixa na frente do cinto |
| CYCLOPS_97_CINTO/CINTO_FIVELA_FUNDO_preto.stl | 1 | encaixa no rebaixo da base |
| CYCLOPS_97_CINTO/CINTO_FIVELA_X_vermelho.stl | 1 | cola sobre o fundo preto |
| CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_PLACA_RETA_trechoA_48.8mm.stl | 5 | amarelo – trecho A; costas planas, sem suporte |
| CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_PLACA_RETA_trechoB_49.0mm.stl | 8 | amarelo – trecho B; costas planas, sem suporte |
| CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_PLACA_RETA_trechoC_45.8mm.stl | 6 | amarelo – trecho C; costas planas, sem suporte |
| CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_PLACA_RETA_trechoD_45.5mm.stl | 5 | amarelo – trecho D; costas planas, sem suporte |
| CYCLOPS_97_BANDOLEIRA/ALTERNATIVA_CURVA/BANDOLEIRA_PLACA_CURVA_xx.stl | 1 | 6 placas diferentes (cada uma ×1) – só nos trechos de curva forte (ombros) |
| CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_EMBLEMA_BASE_amarelo.stl | 1 | disco do peito |
| CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_EMBLEMA_FUNDO_preto.stl | 1 | encaixa no rebaixo |
| CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_EMBLEMA_X_vermelho.stl | 1 | cola sobre o fundo preto |
| CYCLOPS_97_BANDOLEIRA/BANDOLEIRA_JUNCAO_COSTAS_amarelo.stl | 1 | disco liso onde as 3 tiras se encontram nas costas |

## Dicas de impressão e montagem

- Cada placa da bandoleira tem um **canal nas costas de 3.35 cm** para a fita de 3.2 cm passar; pré-fure/ costure a fita antes de colar as placas.
- Para peças flexíveis, imprima em **TPU** (principalmente as curvas dos ombros e os bolsos do cinto).
- Prender a bandoleira no cinto: alongue as pontas internas da fita (D e C) e fixe por baixo dos bolsos com **fivela ou ímãs**.
- O velcro/fivela de fechamento do cinto fica atrás da fivela com o X (frente).
- Trocar `--placa 9` gera menos peças (mais longas); `--curvas-todas` exporta tudo curvo.

## Placas da bandoleira (trecho, nº, tipo, tolerância ±mm, vão mm)

- A #1: reta, 48.8 mm de comprimento, ±0.1 mm de desvio, vão 2.0 mm
- A #2: reta, 48.8 mm de comprimento, ±0.4 mm de desvio, vão 2.0 mm
- A #3: CURVA, 48.8 mm de comprimento, ±3.3 mm de desvio, vão 2.0 mm
- A #4: reta, 48.8 mm de comprimento, ±1.2 mm de desvio, vão 2.0 mm
- A #5: reta, 48.8 mm de comprimento, ±0.9 mm de desvio, vão 2.0 mm
- A #6: CURVA, 48.8 mm de comprimento, ±1.5 mm de desvio, vão 2.0 mm
- A #7: CURVA, 48.8 mm de comprimento, ±3.3 mm de desvio, vão 2.0 mm
- A #8: reta, 48.8 mm de comprimento, ±0.2 mm de desvio, vão 2.0 mm
- B #1: reta, 49.0 mm de comprimento, ±0.4 mm de desvio, vão 2.0 mm
- B #2: reta, 49.0 mm de comprimento, ±0.2 mm de desvio, vão 2.0 mm
- B #3: reta, 49.0 mm de comprimento, ±0.1 mm de desvio, vão 2.0 mm
- B #4: reta, 49.0 mm de comprimento, ±1.4 mm de desvio, vão 2.0 mm
- B #5: CURVA, 49.0 mm de comprimento, ±2.3 mm de desvio, vão 2.0 mm
- B #6: reta, 49.0 mm de comprimento, ±1.1 mm de desvio, vão 2.0 mm
- B #7: CURVA, 49.0 mm de comprimento, ±1.5 mm de desvio, vão 2.0 mm
- B #8: CURVA, 49.0 mm de comprimento, ±3.5 mm de desvio, vão 2.0 mm
- B #9: reta, 49.0 mm de comprimento, ±0.3 mm de desvio, vão 2.0 mm
- B #10: reta, 49.0 mm de comprimento, ±0.3 mm de desvio, vão 2.0 mm
- B #11: reta, 49.0 mm de comprimento, ±0.3 mm de desvio, vão 2.0 mm
- C #1: reta, 45.8 mm de comprimento, ±0.6 mm de desvio, vão 2.0 mm
- C #2: reta, 45.8 mm de comprimento, ±0.1 mm de desvio, vão 2.0 mm
- C #3: reta, 45.8 mm de comprimento, ±0.1 mm de desvio, vão 2.0 mm
- C #4: reta, 45.8 mm de comprimento, ±0.0 mm de desvio, vão 2.0 mm
- C #5: reta, 45.8 mm de comprimento, ±0.1 mm de desvio, vão 2.0 mm
- C #6: reta, 45.8 mm de comprimento, ±0.1 mm de desvio, vão 2.0 mm
- D #1: reta, 45.5 mm de comprimento, ±0.1 mm de desvio, vão 2.0 mm
- D #2: reta, 45.5 mm de comprimento, ±0.1 mm de desvio, vão 2.0 mm
- D #3: reta, 45.5 mm de comprimento, ±0.0 mm de desvio, vão 2.0 mm
- D #4: reta, 45.5 mm de comprimento, ±0.1 mm de desvio, vão 2.0 mm
- D #5: reta, 45.5 mm de comprimento, ±0.1 mm de desvio, vão 2.0 mm
