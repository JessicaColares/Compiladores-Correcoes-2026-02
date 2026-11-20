import os, subprocess, shutil, sys, csv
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

    # ============================================================
    # ENCONTRA O ARQUIVO PRINCIPAL
    # ============================================================
    def find_main_py(self):
        """Encontra o arquivo Python principal (main.py tem prioridade absoluta)."""
        py_files = list(self.student_dir.glob("*.py"))
        if not py_files:
            return None

        # Filtra auxiliares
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
        ]

        if not py_files:
            return None

        # 1. PRIORIDADE ABSOLUTA: main.py (e variantes)
        priority_main = ["main.py", "Main.py", "MAIN.py",
                         "Principal.py", "principal.py"]
        for py_file in py_files:
            if py_file.name in priority_main:
                return py_file

        # 2. PRIORIDADE SECUNDÁRIA: outros entrypoints comuns
        secondary = ["app.py", "run.py", "otimizador.py", "Otimizador.py",
                     "optimizer.py", "Optimizer.py"]
        for py_file in py_files:
            if py_file.name in secondary:
                return py_file

        # 3. FALLBACK: o primeiro .py (ordenado alfabeticamente)
        return sorted(py_files, key=lambda f: f.name)[0]

    # ============================================================
    # COPIA TESTES E GABARITOS
    # ============================================================
    def copy_test_files(self):
        """Copia .tac de Testes/ e .expected de Gabaritos/ para a pasta do aluno."""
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

        print_flush(f"  Copiados: {copied_tac} .tac + {copied_expected} .expected")
        return True

    # ============================================================
    # PROCURA ARQUIVO DE SAÍDA (NOVO)
    # ============================================================
    def find_output_file(self, base_name):
        """Procura qualquer arquivo de saída gerado pelo aluno.

        Cobre padrões comuns:
          test01.out, test01.optimized, test01.txt
          test01_otimizado.tac, test01_otimizado.txt
          test01_out.tac, test01_out.txt
          test01.result, test01.output
          test01_res.txt, etc.
        """
        # 1. Extensões comuns com o nome exato
        for ext in ['.out', '.optimized', '.tac.out', '.txt',
                    '.res', '.output', '.result', '.log']:
            candidate = self.student_dir / f"{base_name}{ext}"
            if candidate.exists() and candidate.is_file():
                # Ignora arquivos vazios (provável lixo)
                if candidate.stat().st_size > 0:
                    return candidate

        # 2. Sufixos comuns com o nome base
        for suffix in ['_otimizado', '_out', '_output', '_otimizado_tac',
                       '_optimized', '_result', '_res']:
            for ext in ['.tac', '.txt', '.out', '.result']:
                candidate = self.student_dir / f"{base_name}{suffix}{ext}"
                if candidate.exists() and candidate.is_file():
                    if candidate.stat().st_size > 0:
                        return candidate

        # 3. Fallback: qualquer arquivo que contenha o base_name
        for f in self.student_dir.iterdir():
            if not f.is_file():
                continue
            # Ignora fontes, jars, markdown
            if f.suffix in ['.py', '.tac', '.expected', '.md', '.jar',
                            '.class', '.pyc', '.pyo']:
                continue
            # Ignora o próprio teste de entrada
            if f.name == f"{base_name}.tac":
                continue
            # Precisa conter o base_name
            if base_name in f.name and f.stat().st_size > 0:
                return f

        return None

    # ============================================================
    # EXECUTA UM TESTE (NOVO)
    # ============================================================
    def run_test(self, test_file, main_py):
        """Executa o otimizador em um teste e captura a saída.

        Estratégias (em ordem):
          1. Chamar com 1 argumento (entrada) — padrão
          2. Se falhar com "required", chamar com 2 argumentos (entrada + saída)
          3. Se gerou arquivo de saída, usar seu conteúdo
        """
        tac_path = self.student_dir / test_file
        if not tac_path.exists():
            return "Arquivo não encontrado", False, None

        base_name = test_file.rsplit('.', 1)[0]
        original_dir = os.getcwd()
        os.chdir(self.student_dir)

        try:
            # 1. Tentativa padrão: 1 argumento
            cmd = [sys.executable, str(main_py.resolve()), test_file]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            output = result.stdout + result.stderr
            has_error = result.returncode != 0

            # 2. Se falhou com "required" (argparse), tenta 2 argumentos
            if has_error and output and "required" in output.lower():
                # Tenta com saída em .tac
                output_path = self.student_dir / f"{base_name}_out.tac"
                cmd = [sys.executable, str(main_py.resolve()), test_file, str(output_path)]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                output = result.stdout + result.stderr
                has_error = result.returncode != 0

                # Se não gerou o arquivo esperado, tenta com .txt
                if not output_path.exists() or output_path.stat().st_size == 0:
                    output_path2 = self.student_dir / f"{base_name}_out.txt"
                    cmd = [sys.executable, str(main_py.resolve()), test_file, str(output_path2)]
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                    output = result.stdout + result.stderr
                    has_error = result.returncode != 0
                    if output_path2.exists() and output_path2.stat().st_size > 0:
                        output_path = output_path2

            # 3. Procura arquivo de saída (qualquer nome)
            output_file = self.find_output_file(base_name)

            # 4. Se gerou arquivo, usa seu conteúdo (mais confiável que stdout)
            if output_file:
                output = output_file.read_text(encoding='utf-8', errors='replace')
                # Se o arquivo tem conteúdo válido, considera sucesso
                if output.strip():
                    has_error = False

            # 5. Detecta Traceback
            if output and "Traceback" in output:
                has_error = True

            return output, has_error, output_file

        except subprocess.TimeoutExpired:
            return "Timeout (15s)", True, None
        except Exception as e:
            return f"Erro: {str(e)}", True, None
        finally:
            os.chdir(original_dir)

    # ============================================================
    # NORMALIZA E COMPARA
    # ============================================================
    def normalize(self, text):
        """Normaliza a saída para comparação: remove espaços, linhas vazias."""
        lines = []
        for line in text.strip().splitlines():
            line = line.strip()
            if line:
                lines.append(line)
        return lines

    def compare_output(self, actual, expected):
        """Compara saída real com gabarito. Retorna (score, motivo)."""
        actual_lines = self.normalize(actual)
        expected_lines = self.normalize(expected)

        if not expected_lines:
            return 0.0, "Gabarito vazio"

        if not actual_lines:
            return 0.0, "Aluno não produziu saída"

        matched = 0
        for exp_line in expected_lines:
            if exp_line in actual_lines:
                matched += 1

        ratio = matched / len(expected_lines)

        if ratio == 1.0:
            return 1.0, "Saída idêntica ao gabarito"
        elif ratio >= 0.8:
            return 0.8, f"{matched}/{len(expected_lines)} linhas corretas"
        elif ratio >= 0.5:
            return 0.5, f"{matched}/{len(expected_lines)} linhas corretas"
        elif ratio > 0:
            return 0.3, f"{matched}/{len(expected_lines)} linhas corretas"
        else:
            return 0.0, "Nenhuma linha corresponde ao gabarito"

    # ============================================================
    # AVALIA O ALUNO
    # ============================================================
    def grade(self):
        """Avalia o aluno."""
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
            ('test01.tac', 'Simplificação básica (x*1, x+0, x*0, x/1)'),
            ('test02.tac', 'Propagação pura'),
            ('test03.tac', 'Propagação de constantes'),
            ('test04.tac', 'Eliminação de subexpressões comuns'),
            ('test05.tac', 'Simplificação + propagação'),
            ('test06.tac', 'CSE puro'),
            ('test07.tac', 'Loop com simplificação'),
            ('test08.tac', 'CSE com constantes'),
            ('test09.tac', 'Propagação (controle)'),
            ('test10.tac', 'Função com simplificação'),
        ]

        test_scores = []
        results = {}

        print_flush(f"\n{Colors.BOLD}Executando testes...{Colors.END}")

        for i, (test_file, description) in enumerate(tests, 1):
            print_flush(f"\n  {Colors.BOLD}Teste {i}:{Colors.END} {test_file} ({description})")

            output, has_error, output_file = self.run_test(test_file, main_py)

            if has_error:
                print_flush(f"    {Colors.RED}✗ Falhou{Colors.END} (erro de execução)")
                score = 0.3
                if output and "Traceback" in output:
                    preview = output[:200].replace('\n', ' ').strip()
                    print_flush(f"    Saída: {preview}...")
            else:
                expected_file = self.student_dir / test_file.replace('.tac', '.expected')
                if expected_file.exists():
                    expected = expected_file.read_text(encoding='utf-8', errors='replace')
                    score, motivo = self.compare_output(output, expected)
                    if score == 1.0:
                        print_flush(f"    {Colors.GREEN}✓ Passou{Colors.END} — {motivo}")
                    elif score >= 0.5:
                        print_flush(f"    {Colors.YELLOW}⚠ Parcial{Colors.END} — {motivo}")
                    else:
                        print_flush(f"    {Colors.RED}✗ Falhou{Colors.END} — {motivo}")
                else:
                    score = 0.0
                    print_flush(f"    {Colors.RED}✗ Gabarito não encontrado{Colors.END} ({expected_file.name})")

            test_scores.append(score)
            results[f"teste_{i}"] = {"score": score}

        total_score = sum(test_scores)

        base_bonus = 0.0
        if main_py:
            base_bonus += 1.0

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

    # ============================================================
    # ATUALIZA NOTA.MD
    # ============================================================
    def update_nota_md(self, results, final_score):
        """Atualiza o nota.md do aluno."""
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
                if test_index <= 10:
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
    print_flush(f"{Colors.BOLD}Corretor Automático - Atividade 09 (Otimização Parte 1){Colors.END}")
    print_flush(f"{Colors.CYAN}{'='*60}{Colors.END}")

    # Verifica nota.md modelo
    nota_modelo = base_dir / "nota.md"
    if not nota_modelo.exists():
        print_flush(f"{Colors.RED}✗ nota.md não encontrado na pasta atual!{Colors.END}")
        return
    print_flush(f"{Colors.GREEN}✓ nota.md encontrado{Colors.END}")

    # Verifica pasta Alunos
    alunos_dir = base_dir / "Alunos"
    if not alunos_dir.exists():
        print_flush(f"{Colors.RED}✗ Pasta 'Alunos' não encontrada!{Colors.END}")
        return
    print_flush(f"{Colors.GREEN}✓ Pasta 'Alunos' encontrada{Colors.END}")

    # Verifica pasta Testes
    testes_dir = base_dir / "Testes"
    if not testes_dir.exists():
        print_flush(f"{Colors.RED}✗ Pasta 'Testes' não encontrada!{Colors.END}")
        return
    test_count = len(list(testes_dir.glob("*.tac")))
    print_flush(f"{Colors.GREEN}✓ Pasta 'Testes' encontrada ({test_count} arquivos .tac){Colors.END}")

    # Verifica pasta Gabaritos
    gabaritos_dir = base_dir / "Gabaritos"
    if not gabaritos_dir.exists():
        print_flush(f"{Colors.RED}✗ Pasta 'Gabaritos' não encontrada!{Colors.END}")
        return
    gab_count = len(list(gabaritos_dir.glob("*.expected")))
    print_flush(f"{Colors.GREEN}✓ Pasta 'Gabaritos' encontrada ({gab_count} arquivos .expected){Colors.END}")

    if gab_count < test_count:
        print_flush(f"{Colors.YELLOW}⚠ Atenção: {gab_count} gabaritos para {test_count} testes{Colors.END}")
        print_flush(f"{Colors.YELLOW}  Verifique se todos os .expected estão em Gabaritos/{Colors.END}")

    students = [d for d in alunos_dir.iterdir()
                if d.is_dir() and not d.name.startswith('.')]
    if not students:
        print_flush(f"{Colors.YELLOW}Nenhum aluno encontrado na pasta Alunos.{Colors.END}")
        return

    print_flush(f"\nEncontrados {len(students)} alunos")
    print_flush(f"Timeout por teste: {Colors.BOLD}15 segundos{Colors.END}")
    print_flush(f"Critério: {Colors.BOLD}1.0 idêntico / 0.8 ≥80% / 0.5 ≥50% / 0.3 parcial / 0.0 nenhuma{Colors.END}\n")

    # Copia nota.md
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

    # Avaliação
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

    # CSV
    csv_file = base_dir / "notas_finais.csv"
    with open(csv_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["Aluno", "Nota Final", "Status"])
        for aluno, score in sorted(results.items(), key=lambda x: x[1], reverse=True):
            status = "Aprovado" if score >= 5.0 else "Reprovado"
            writer.writerow([aluno, f"{score:.1f}", status])

    # Relatório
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