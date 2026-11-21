import os, subprocess, shutil, sys, csv, difflib
from pathlib import Path

# Cores para terminal
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    END = '\033[0m'

# ----------------------------------------------------------------
# CONFIGURAÇÕES DO CORRETOR
# ----------------------------------------------------------------
BONUS_BASE = 1.0          # pontos por entregar um arquivo Python (use 0.0 para remover)
INCLUIR_TESTE_11 = True  # True: inclui test11 (CSE com redefinição); exige test11.tac/.expected
MAX_LINHAS_DIFF = 12      # quantas linhas de diferença mostrar quando o teste não passa 100%


def print_flush(msg, end='\n'):
    print(msg, end=end, flush=True)


class OtimizadorGrader:
    ARQUIVOS_AUXILIARES = {
        'setup.py', 'test_otimizador', 'conftest',
    }

    def __init__(self, student_dir):
        self.student_dir = Path(student_dir)
        self.student_name = self.student_dir.name
        self.gabaritos_dir = Path("Gabaritos")

    def find_main_py(self):
        py_files = list(self.student_dir.glob("*.py"))
        if not py_files:
            return None

        py_files = [
            f for f in py_files
            if f.stem not in self.ARQUIVOS_AUXILIARES
            and not f.stem.startswith('test_')
            and not f.stem.endswith('_test')
            and 'visitor' not in f.stem.lower()
            and 'parser' not in f.stem.lower()
            and 'lexer' not in f.stem.lower()
            and 'generated' not in f.stem.lower()
            and 'simplificacao' not in f.stem.lower()
            and 'propagacao' not in f.stem.lower()
            and 'eliminacao' not in f.stem.lower()
            and 'dobramento' not in f.stem.lower()
            and 'codigo_morto' not in f.stem.lower()
            and 'dead_code' not in f.stem.lower()
            and 'constant_folding' not in f.stem.lower()
        ]

        if not py_files:
            return None

        priority_main = ["main.py", "Main.py", "MAIN.py",
                         "Principal.py", "principal.py"]
        for py_file in py_files:
            if py_file.name in priority_main:
                return py_file

        secondary = ["app.py", "run.py", "otimizador.py", "Otimizador.py",
                     "optimizer.py", "Optimizer.py"]
        for py_file in py_files:
            if py_file.name in secondary:
                return py_file

        return sorted(py_files, key=lambda f: f.name)[0]

    def copy_test_files(self):
        testes_dir = Path("Testes")
        if not testes_dir.exists():
            print_flush(f"{Colors.RED}✗ Pasta Testes não encontrada!{Colors.END}")
            return False
        if not self.gabaritos_dir.exists():
            print_flush(f"{Colors.RED}✗ Pasta Gabaritos não encontrada!{Colors.END}")
            return False

        copied_tac = 0
        for test_file in testes_dir.glob("*.tac"):
            shutil.copy(test_file, self.student_dir / test_file.name)
            copied_tac += 1

        # remove gabaritos alternativos de execuções anteriores
        for velho in self.student_dir.glob("test??.alt*.expected"):
            velho.unlink()

        copied_expected = 0
        for expected_file in self.gabaritos_dir.glob("*.expected"):
            shutil.copy(expected_file, self.student_dir / expected_file.name)
            copied_expected += 1

        if copied_tac == 0:
            print_flush(f"{Colors.YELLOW}⚠ Nenhum .tac encontrado em Testes/{Colors.END}")
            return False
        if copied_expected == 0:
            print_flush(f"{Colors.RED}✗ Nenhum .expected encontrado em Gabaritos/{Colors.END}")
            return False

        principais = len(list(self.gabaritos_dir.glob("test??.expected")))
        print_flush(f"  Copiados: {copied_tac} .tac + {principais} .expected "
                    f"(+ {copied_expected - principais} alternativos)")
        return True

    def snapshot(self):
        """Registra os arquivos da pasta do aluno (nome -> data de modificação)."""
        return {f.name: f.stat().st_mtime_ns
                for f in self.student_dir.iterdir() if f.is_file()}

    def gerado_agora(self, caminho, antes):
        """True se o arquivo foi criado ou modificado depois do snapshot.

        Evita ler como "saída" arquivos antigos ou do próprio aluno
        (por exemplo, um test03.txt que seja um teste dele).
        """
        try:
            return antes.get(caminho.name) != caminho.stat().st_mtime_ns
        except OSError:
            return False

    def find_output_file(self, base_name, antes):
        for ext in ['.out', '.optimized', '.tac.out', '.txt', '.otim.tac',
                    '.optimized.tac', '.opt.tac', '.res', '.output', '.result',
                    '.log', '.otimizado.tac', '.out.tac', '.out.txt',
                    '.optimized.txt', '.otim.txt']:
            candidate = self.student_dir / f"{base_name}{ext}"
            if candidate.is_file() and candidate.stat().st_size > 0 \
                    and self.gerado_agora(candidate, antes):
                return candidate

        for suffix in ['_otimizado', '_out', '_output', '_otimizado_tac',
                       '_optimized', '_result', '_res', '.otim', '.opt']:
            for ext in ['.tac', '.txt', '.out', '.result']:
                candidate = self.student_dir / f"{base_name}{suffix}{ext}"
                if candidate.is_file() and candidate.stat().st_size > 0 \
                        and self.gerado_agora(candidate, antes):
                    return candidate

        for f in self.student_dir.iterdir():
            if not f.is_file():
                continue
            if f.suffix in ['.py', '.tac', '.expected', '.md', '.jar',
                            '.class', '.pyc', '.pyo']:
                continue
            if base_name in f.name and f.stat().st_size > 0 \
                    and self.gerado_agora(f, antes):
                return f

        return None

    def run_test(self, test_file, main_py):
        """Executa o programa do aluno.

        Retorna (saida, houve_erro, arquivo_de_saida, stderr).
        A saída vem do stdout, ou de um arquivo criado/modificado durante
        esta execução. O stderr NÃO entra na comparação.
        """
        tac_path = self.student_dir / test_file
        if not tac_path.exists():
            return "Arquivo não encontrado", True, None, ""

        base_name = test_file.rsplit('.', 1)[0]

        # remove saídas que o próprio corretor gerou em execuções anteriores
        for nome in (f"{base_name}_out.tac", f"{base_name}_out.txt"):
            antigo = self.student_dir / nome
            if antigo.exists():
                antigo.unlink()

        antes = self.snapshot()
        original_dir = os.getcwd()
        os.chdir(self.student_dir)

        try:
            cmd = [sys.executable, str(main_py.resolve()), test_file]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            stdout, stderr = result.stdout, result.stderr
            has_error = result.returncode != 0
            output_file = None

            # alguns programas exigem o arquivo de saída como argumento
            if has_error and "required" in (stdout + stderr).lower():
                output_path = self.student_dir / f"{base_name}_out.tac"
                cmd = [sys.executable, str(main_py.resolve()), test_file, str(output_path)]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                stdout, stderr = result.stdout, result.stderr
                has_error = result.returncode != 0
                if output_path.exists() and output_path.stat().st_size > 0:
                    output_file = output_path

                if has_error and "required" in (stdout + stderr).lower():
                    output_path2 = self.student_dir / f"{base_name}_out.txt"
                    cmd = [sys.executable, str(main_py.resolve()), test_file, "-o", str(output_path2)]
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                    stdout, stderr = result.stdout, result.stderr
                    has_error = result.returncode != 0
                    if output_path2.exists() and output_path2.stat().st_size > 0:
                        output_file = output_path2

            found_file = self.find_output_file(base_name, antes)
            if found_file:
                output_file = found_file

            if output_file:
                output = output_file.read_text(encoding='utf-8', errors='replace')
                if output.strip():
                    has_error = False
            else:
                output = stdout
                if "Traceback" in stderr:
                    has_error = True

            if "Traceback" in output:
                has_error = True

            return output, has_error, output_file, stderr

        except subprocess.TimeoutExpired:
            return "Timeout (15s)", True, None, ""
        except Exception as e:
            return f"Erro: {str(e)}", True, None, ""
        finally:
            os.chdir(original_dir)

    def normalize(self, text):
        """Quebra em linhas, ignora linhas vazias e normaliza espaços."""
        lines = []
        for line in text.strip().splitlines():
            line = " ".join(line.split())
            if line:
                lines.append(line)
        return lines

    def extrair_codigo(self, text):
        """Se o programa imprime cabeçalhos de depuração (linhas começando com
        '===' ou '---'), considera só o que vem depois do último cabeçalho."""
        linhas = self.normalize(text)
        ultimo = -1
        for n, linha in enumerate(linhas):
            if linha.startswith("===") or linha.startswith("---"):
                ultimo = n
        return linhas[ultimo + 1:] if ultimo >= 0 else linhas

    # ============================================================
    # COMPARAÇÃO EXATA (ordem e linhas extras contam)
    # ============================================================
    def compare_output(self, actual, expected):
        """Compara saída e gabarito linha a linha, em ordem.

        ratio = linhas coincidentes (em ordem) / max(esperadas, recebidas),
        então linhas faltando OU sobrando reduzem a nota.

          - 1.0 se ratio >= 0.9
          - 0.8 se ratio >= 0.7
          - 0.5 se ratio >= 0.5
          - 0.3 se ratio > 0
          - 0.0 se nada

        Retorna (nota, mensagem, linhas_de_diferenca, ratio).
        """
        esperado = self.normalize(expected)
        recebido = self.extrair_codigo(actual)

        if not esperado:
            return 0.0, "Gabarito vazio", [], 0.0
        if not recebido:
            return 0.0, "Aluno não produziu saída", [], 0.0

        sm = difflib.SequenceMatcher(None, esperado, recebido, autojunk=False)
        acertos = sum(b.size for b in sm.get_matching_blocks())
        total = max(len(esperado), len(recebido))
        ratio = acertos / total

        diff = [l for l in difflib.unified_diff(esperado, recebido,
                                                lineterm="", n=0)
                if (l.startswith("-") or l.startswith("+"))
                and not l.startswith("---") and not l.startswith("+++")]

        detalhe = f"{acertos}/{total} linhas corretas (esperadas {len(esperado)}, recebidas {len(recebido)})"
        if ratio >= 0.9:
            return 1.0, detalhe + " (≥90%)", diff, ratio
        elif ratio >= 0.7:
            return 0.8, detalhe + " (≥70%)", diff, ratio
        elif ratio >= 0.5:
            return 0.5, detalhe + " (≥50%)", diff, ratio
        elif ratio > 0:
            return 0.3, detalhe, diff, ratio
        else:
            return 0.0, "Nenhuma linha corresponde ao gabarito", diff, ratio

    def melhor_gabarito(self, output, expected_file):
        """Compara com o gabarito principal e com os alternativos (testNN.altK.expected),
        que são combinações de otimizações extras válidas. Vale a melhor nota."""
        base = expected_file.name[:-len(".expected")]
        candidatos = [("conservador", expected_file)]
        candidatos += [(f"alternativo {n}", f)
                       for n, f in enumerate(sorted(self.student_dir.glob(f"{base}.alt*.expected")), 1)]
        melhor = None
        for nome, arq in candidatos:
            texto = arq.read_text(encoding='utf-8', errors='replace')
            score, motivo, diff, ratio = self.compare_output(output, texto)
            if melhor is None or (score, ratio) > (melhor[0], melhor[3]):
                melhor = (score, motivo, diff, ratio, nome)
        return melhor

    def grade(self):
        print_flush(f"\n{Colors.CYAN}{'='*60}{Colors.END}")
        print_flush(f"{Colors.BOLD}Avaliando: {self.student_name}{Colors.END}")
        print_flush(f"{Colors.CYAN}{'='*60}{Colors.END}")

        main_py = self.find_main_py()
        if not main_py:
            print_flush(f"{Colors.RED}✗ Nenhum arquivo Python encontrado{Colors.END}")
            return 0.0

        print_flush(f"  Arquivo Python: {main_py.name}")

        print_flush(f"\n{Colors.BOLD}Copiando arquivos de teste e gabaritos...{Colors.END}")
        if not self.copy_test_files():
            print_flush(f"{Colors.RED}✗ Falha ao copiar arquivos de teste{Colors.END}")
            return 0.0

        tests = [
            ('test01.tac', 'Propagação pura'),
            ('test02.tac', 'CSE puro'),
            ('test03.tac', 'Dobramento puro'),
            ('test04.tac', 'Dobramento puro (2)'),
            ('test05.tac', 'Propagação + simplificação'),
            ('test06.tac', 'Código morto (instrução)'),
            ('test07.tac', 'Código morto (rótulo)'),
            ('test08.tac', 'Código morto (goto)'),
            ('test09.tac', 'CSE + código morto'),
            ('test10.tac', 'CSE + dobramento + código morto'),
        ]

        if INCLUIR_TESTE_11:
            tests.append(('test11.tac', 'CSE: invalidação por redefinição'))

        test_scores = []
        results = {}

        print_flush(f"\n{Colors.BOLD}Executando testes...{Colors.END}")

        for i, (test_file, description) in enumerate(tests, 1):
            print_flush(f"\n  {Colors.BOLD}Teste {i}:{Colors.END} {test_file} ({description})")

            output, has_error, output_file, stderr = self.run_test(test_file, main_py)
            origem = f"arquivo {output_file.name}" if output_file else "stdout"
            diff = []

            if has_error:
                print_flush(f"    {Colors.RED}✗ Falhou{Colors.END} (erro de execução)")
                score = 0.0
                detalhe_erro = (stderr or output or "").strip()
                if detalhe_erro:
                    preview = detalhe_erro[-300:].replace('\n', ' ')
                    print_flush(f"    Saída de erro: {preview}")
            else:
                expected_file = self.student_dir / test_file.replace('.tac', '.expected')
                if expected_file.exists():
                    score, motivo, diff, _, nome_gab = self.melhor_gabarito(output, expected_file)
                    if nome_gab != "conservador":
                        motivo += f" [gabarito {nome_gab}]"
                    if score == 1.0:
                        print_flush(f"    {Colors.GREEN}✓ Passou{Colors.END} — {motivo}")
                    elif score >= 0.5:
                        print_flush(f"    {Colors.YELLOW}⚠ Parcial{Colors.END} — {motivo}")
                    else:
                        print_flush(f"    {Colors.RED}✗ Falhou{Colors.END} — {motivo}")
                else:
                    score = 0.0
                    print_flush(f"    {Colors.RED}✗ Gabarito não encontrado{Colors.END} ({expected_file.name})")

            if not has_error and score < 1.0:
                print_flush(f"    Origem da saída: {origem}")
                for linha_diff in diff[:MAX_LINHAS_DIFF]:
                    print_flush(f"      {linha_diff}")
                if len(diff) > MAX_LINHAS_DIFF:
                    print_flush(f"      ... (+{len(diff) - MAX_LINHAS_DIFF} linhas)")
                if not diff and score == 0.0:
                    print_flush(f"      Saída recebida: {output.strip()[:200]!r}")

            test_scores.append(score)
            results[f"teste_{i}"] = {"score": score}

        # mantém a escala 0-10 mesmo se o número de testes mudar
        total_score = sum(test_scores) * 10.0 / len(tests)

        base_bonus = BONUS_BASE if main_py else 0.0

        final_score = min(10.0, total_score + base_bonus)

        print_flush(f"\n{Colors.BOLD}Nota final: {final_score:.1f}/10.0{Colors.END}")
        if final_score >= 8.0:
            print_flush(f"  {Colors.GREEN}🎉 Parabéns! Trabalho muito bom!{Colors.END}")
        elif final_score >= 5.0:
            print_flush(f"  {Colors.YELLOW}👍 Trabalho aceito!{Colors.END}")
        else:
            print_flush(f"  {Colors.RED}⚠ Precisa revisar o trabalho.{Colors.END}")

        self.update_nota_md(results, final_score)
        return final_score

    def update_nota_md(self, results, final_score):
        nota_path = self.student_dir / "nota.md"
        if not nota_path.exists():
            print_flush(f"{Colors.YELLOW}⚠ nota.md não encontrado em {self.student_name}{Colors.END}")
            return

        with open(nota_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        new_lines = []
        test_index = 1

        for line in lines:
            if "ponto:" in line.lower() and "## Nota Final:" not in line and "Observação" not in line:
                if test_index <= len(results):
                    key = f"teste_{test_index}"
                    if key in results:
                        new_lines.append(f"ponto: {results[key]['score']:.1f}\n")
                        test_index += 1
                        continue
                new_lines.append(line)
            else:
                new_lines.append(line)

        for i, line in enumerate(new_lines):
            if "## Nota Final:" in line:
                new_lines[i] = f"## Nota Final: {final_score:.1f}\n"
                break

        with open(nota_path, 'w', encoding='utf-8') as f:
            f.writelines(new_lines)


# ================================================================
# MAIN
# ================================================================
def main():
    base_dir = Path.cwd()

    print_flush(f"{Colors.CYAN}{'='*60}{Colors.END}")
    print_flush(f"{Colors.BOLD}Corretor Automático - Atividade 10 (Otimização Parte 2){Colors.END}")
    print_flush(f"{Colors.CYAN}{'='*60}{Colors.END}")

    nota_modelo = base_dir / "nota.md"
    if not nota_modelo.exists():
        print_flush(f"{Colors.RED}✗ nota.md não encontrado na pasta atual!{Colors.END}")
        return
    print_flush(f"{Colors.GREEN}✓ nota.md encontrado{Colors.END}")

    alunos_dir = base_dir / "Alunos"
    if not alunos_dir.exists():
        print_flush(f"{Colors.RED}✗ Pasta 'Alunos' não encontrada!{Colors.END}")
        return
    print_flush(f"{Colors.GREEN}✓ Pasta 'Alunos' encontrada{Colors.END}")

    testes_dir = base_dir / "Testes"
    if not testes_dir.exists():
        print_flush(f"{Colors.RED}✗ Pasta 'Testes' não encontrada!{Colors.END}")
        return
    test_count = len(list(testes_dir.glob("*.tac")))
    print_flush(f"{Colors.GREEN}✓ Pasta 'Testes' encontrada ({test_count} arquivos .tac){Colors.END}")

    gabaritos_dir = base_dir / "Gabaritos"
    if not gabaritos_dir.exists():
        print_flush(f"{Colors.RED}✗ Pasta 'Gabaritos' não encontrada!{Colors.END}")
        return
    gab_count = len(list(gabaritos_dir.glob("test??.expected")))
    print_flush(f"{Colors.GREEN}✓ Pasta 'Gabaritos' encontrada ({gab_count} arquivos .expected){Colors.END}")

    if gab_count < test_count:
        print_flush(f"{Colors.YELLOW}⚠ Atenção: {gab_count} gabaritos para {test_count} testes{Colors.END}")

    students = [d for d in alunos_dir.iterdir()
                if d.is_dir() and not d.name.startswith('.')]
    if not students:
        print_flush(f"{Colors.YELLOW}Nenhum aluno encontrado na pasta Alunos.{Colors.END}")
        return

    print_flush(f"\nEncontrados {len(students)} alunos")
    print_flush(f"Timeout por teste: {Colors.BOLD}15 segundos{Colors.END}")
    print_flush(f"Critério: {Colors.BOLD}1.0 ≥90% / 0.8 ≥70% / 0.5 ≥50% / 0.3 parcial / 0.0 nenhuma{Colors.END}")
    print_flush(f"Comparação: {Colors.BOLD}exata (ordem e linhas extras contam), aceitando gabaritos alternativos{Colors.END}; bônus base: {BONUS_BASE:.1f}\n")

    print_flush(f"\n{Colors.BOLD}Copiando nota.md...{Colors.END}")
    nota_copiados = 0
    for i, sd in enumerate(students, 1):
        try:
            nome_curto = sd.name[:40] + "..." if len(sd.name) > 40 else sd.name
            shutil.copy(nota_modelo, sd / "nota.md")
            nota_copiados += 1
            print_flush(f"  [{i}/{len(students)}] {nome_curto} - {Colors.GREEN}NOTA+{Colors.END}")
        except Exception as e:
            print_flush(f"  [{i}/{len(students)}] {Colors.RED}✗ {e}{Colors.END}")

    print_flush(f"\n{Colors.GREEN}✓ Resumo:{Colors.END}")
    print_flush(f"  NOTA: {nota_copiados} copiados (sobrescritos)")

    print_flush(f"\n{Colors.BOLD}Iniciando correção...{Colors.END}")

    results = {}
    for i, student_dir in enumerate(students, 1):
        try:
            print_flush(f"\n[{i}/{len(students)}] ", end="")
            grader = OtimizadorGrader(student_dir)
            score = grader.grade()
            results[student_dir.name] = score
        except Exception as e:
            print_flush(f"{Colors.RED}Erro ao avaliar {student_dir.name}: {e}{Colors.END}")
            results[student_dir.name] = 0.0

    csv_file = base_dir / "notas_finais.csv"
    with open(csv_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["Aluno", "Nota Final", "Status"])
        for aluno, score in sorted(results.items(), key=lambda x: x[1], reverse=True):
            status = "Aprovado" if score >= 5.0 else "Reprovado"
            writer.writerow([aluno, f"{score:.1f}", status])

    print_flush(f"\n{Colors.CYAN}{'#'*80}{Colors.END}")
    print_flush(f"{Colors.BOLD}RELATÓRIO FINAL{Colors.END}")
    print_flush(f"{Colors.CYAN}{'#'*80}{Colors.END}\n")

    print_flush(f"{'ALUNO':<40} {'NOTA':<8} {'STATUS':<10}")
    print_flush("-" * 60)

    for aluno, score in sorted(results.items(), key=lambda x: x[1], reverse=True):
        status = "Aprovado" if score >= 5.0 else "Reprovado"
        status_color = Colors.GREEN if score >= 5.0 else Colors.RED
        nome = aluno[:38] + ".." if len(aluno) > 40 else aluno
        print_flush(f"{nome:<40} {score:<8.1f} {status_color}{status:<10}{Colors.END}")

    scores = list(results.values())
    if scores:
        print_flush(f"\n{Colors.BOLD}ESTATÍSTICAS{Colors.END}")
        print_flush(f"{'Média:':<40} {sum(scores)/len(scores):.1f}")
        print_flush(f"{'Maior nota:':<40} {max(scores):.1f}")
        print_flush(f"{'Menor nota:':<40} {min(scores):.1f}")
        print_flush(f"{'Aprovados:':<40} {sum(1 for s in scores if s >= 5.0)}/{len(scores)}")
        print_flush(f"{'Taxa de aprovação:':<40} {sum(1 for s in scores if s >= 5.0)/len(scores)*100:.0f}%")

    print_flush(f"\nCSV: {csv_file}")


if __name__ == "__main__":
    main()