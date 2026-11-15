import os
import subprocess
import shutil
import sys
import re
from pathlib import Path
import csv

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


class TACGrader:
    # Arquivos gerados pelo ANTLR que NÃO devem ser considerados "main"
    ARQUIVOS_ANTLR = {
        'TACLexer', 'TACParser', 'TACListener', 'TACVisitor',
        'TACBaseListener', 'TACBaseVisitor',
    }

    def __init__(self, student_dir):
        self.student_dir = Path(student_dir)
        self.student_name = self.student_dir.name

    def find_main_py(self):
        """Encontra o arquivo Python principal (ignora gerados pelo ANTLR)."""
        py_files = list(self.student_dir.glob("*.py"))
        if not py_files:
            return None

        py_files = [
            f for f in py_files
            if f.stem not in self.ARQUIVOS_ANTLR
            and not f.stem.endswith('Listener')
            and not f.stem.endswith('Visitor')
        ]

        if not py_files:
            return None

        priority_names = [
            "main.py", "Principal.py", "principal.py",
            "app.py", "run.py", "PrincipalEmulador.py", "PrincipalTAC.py"
        ]
        for py_file in py_files:
            if py_file.name in priority_names:
                return py_file

        return py_files[0]

    def find_grammar_file(self):
        """Encontra o arquivo de gramática (.g ou .g4)."""
        for f in self.student_dir.glob("*.g*"):
            if f.suffix in ['.g', '.g4']:
                return f
        return None

    def compile_grammar(self):
        """Compila a gramática com ANTLR."""
        grammar_file = self.find_grammar_file()
        if not grammar_file:
            return False, "Arquivo de gramática não encontrado"

        antlr_jar = self.student_dir / "antlr-4.13.2-complete.jar"
        if not antlr_jar.exists():
            return False, "ANTLR JAR não encontrado"

        try:
            cmd = [
                "java", "-jar", str(antlr_jar),
                "-Dlanguage=Python3", "-visitor", "-listener",
                str(grammar_file)
            ]
            result = subprocess.run(cmd, cwd=self.student_dir,
                                    capture_output=True, text=True, timeout=30)

            if result.returncode != 0:
                return False, f"Erro na compilação: {result.stderr[:300]}"

            return True, "Compilado com sucesso"
        except subprocess.TimeoutExpired:
            return False, "Timeout na compilação (>30s)"
        except Exception as e:
            return False, f"Erro: {str(e)}"

    def detect_extension(self, main_py):
        """Detecta qual extensão o programa do aluno espera (.3ac, .ir ou .tac)."""
        try:
            with open(main_py, 'r', encoding='utf-8') as f:
                content = f.read()

                if '.3ac' in content:
                    return '.3ac'
                if '.ir' in content:
                    return '.ir'
                if '.tac' in content:
                    return '.tac'

                if 'arquivo.tac' in content or '<arquivo.tac>' in content:
                    return '.tac'
                if 'arquivo.3ac' in content or '<arquivo.3ac>' in content:
                    return '.3ac'
                if 'arquivo.ir' in content or '<arquivo.ir>' in content:
                    return '.ir'

                return '.tac'
        except Exception:
            return '.tac'

    def copy_test_files(self, ext):
        """Copia todos os .tac da pasta Testes para a pasta do aluno com a extensão correta."""
        testes_dir = Path("Testes")
        if not testes_dir.exists():
            print_flush(f"{Colors.RED}✗ Pasta Testes não encontrada!{Colors.END}")
            return False

        copied = 0
        for test_file in testes_dir.glob("*.tac"):
            new_name = test_file.stem + ext
            dest = self.student_dir / new_name
            shutil.copy(test_file, dest)
            copied += 1

        if copied == 0:
            print_flush(f"{Colors.YELLOW}⚠ Nenhum arquivo .tac encontrado em Testes/{Colors.END}")
            return False

        return True

    def _resolve_test_file(self, base_name, ext):
        """Resolve o nome do arquivo de teste, aceitando zero-padded e o formato antigo.

        Prioridade:
          1) testeNN.<ext>  (zero-padded, ex: teste01.tac)
          2) testeN.<ext>   (antigo, ex: teste1.tac)
        Retorna o Path existente ou None.
        """
        # 1) zero-padded
        padded = self.student_dir / f"{base_name}{ext}"
        if padded.exists():
            return padded

        # 2) fallback: remove zero à esquerda de 'teste01' -> 'teste1'
        m = re.match(r'^teste0*(\d+)$', base_name)
        if m:
            old_name = f"teste{m.group(1)}{ext}"
            old = self.student_dir / old_name
            if old.exists():
                return old

        return None

    def run_test(self, test_file, main_py, ext):
        """Executa um teste específico."""
        base_name = test_file.rsplit('.', 1)[0]
        resolved = self._resolve_test_file(base_name, ext)

        if resolved is None:
            return "Arquivo não encontrado", False

        original_dir = os.getcwd()
        os.chdir(self.student_dir)

        try:
            cmd = [sys.executable, str(main_py), resolved.name]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            output = result.stdout + result.stderr
            has_error = result.returncode != 0

            # Tenta com caminho absoluto se falhou por "No such file"
            if not output or "No such file" in output:
                cmd = [sys.executable, str(main_py), str(resolved)]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                output = result.stdout + result.stderr
                has_error = result.returncode != 0

            if output and "Traceback" in output:
                has_error = True

            if output:
                output_lower = output.lower()
                error_keywords = ['erro', 'error', 'mismatched', 'extraneous',
                                  'no viable', 'expecting']
                if any(w in output_lower for w in error_keywords):
                    has_error = True

            return output, has_error

        except subprocess.TimeoutExpired:
            return "Timeout (15s)", True
        except Exception as e:
            return f"Erro: {str(e)}", True
        finally:
            os.chdir(original_dir)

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

        # Compila gramática
        grammar_file = self.find_grammar_file()
        if grammar_file:
            print_flush(f"  Gramática: {grammar_file.name}")
            print_flush(f"\n{Colors.BOLD}Compilando gramática...{Colors.END}")
            compiled, msg = self.compile_grammar()
            if not compiled:
                print_flush(f"{Colors.RED}✗ {msg}{Colors.END}")
            else:
                print_flush(f"{Colors.GREEN}✓ {msg}{Colors.END}")
        else:
            print_flush(f"{Colors.YELLOW}⚠ Nenhum arquivo de gramática encontrado{Colors.END}")

        # Detecta extensão
        ext = self.detect_extension(main_py)
        print_flush(f"  Extensão detectada: {ext}")

        # Copia testes
        print_flush(f"\n{Colors.BOLD}Copiando arquivos de teste...{Colors.END}")
        if not self.copy_test_files(ext):
            print_flush(f"{Colors.RED}✗ Falha ao copiar arquivos de teste{Colors.END}")
            return 0.0
        print_flush(f"{Colors.GREEN}✓ Arquivos de teste copiados (.tac → {ext}){Colors.END}")

        # Nomes zero-padded (teste01 … teste10)
        tests = [
            ('teste01.tac', 'Atribuição simples'),
            ('teste02.tac', 'If-else'),
            ('teste03.tac', 'While'),
            ('teste04.tac', 'Multiplicação'),
            ('teste05.tac', 'Print com string'),
            ('teste06.tac', 'Chamada de função'),
            ('teste07.tac', 'Múltiplas funções'),
            ('teste08.tac', 'Função soma'),
            ('teste09.tac', 'Função multiplicação'),
            ('teste10.tac', 'Múltiplas funções complexas'),
        ]

        test_scores = []
        results = {}

        print_flush(f"\n{Colors.BOLD}Executando testes...{Colors.END}")

        for i, (test_file, description) in enumerate(tests, 1):
            print_flush(f"\n  {Colors.BOLD}Teste {i}:{Colors.END} {test_file} ({description})")

            base_name = test_file.rsplit('.', 1)[0]
            resolved = self._resolve_test_file(base_name, ext)

            if resolved is None:
                print_flush(f"    {Colors.RED}✗ Arquivo não encontrado: {base_name}{ext} (nem {base_name.lstrip('0')}){Colors.END}")
                test_scores.append(0.0)
                results[f"teste_{i}"] = {"score": 0.0}
                continue

            if resolved.name != f"{base_name}{ext}":
                print_flush(f"    {Colors.YELLOW}↪ usando fallback: {resolved.name}{Colors.END}")

            output, has_error = self.run_test(test_file, main_py, ext)

            # Critério generoso
            if not has_error:
                score = 1.0
                print_flush(f"    {Colors.GREEN}✓ Passou{Colors.END}")
            elif output and "Traceback" not in output:
                score = 0.5
                print_flush(f"    {Colors.YELLOW}⚠ Parcial{Colors.END} - Executou com erros")
            else:
                score = 0.3
                print_flush(f"    {Colors.RED}✗ Falhou{Colors.END}")
                if output and len(output) > 0:
                    preview = output[:200].replace('\n', ' ').strip()
                    print_flush(f"    Saída: {preview}...")

            test_scores.append(score)
            results[f"teste_{i}"] = {"score": score}

        total_score = sum(test_scores)

        # Bônus base
        base_bonus = 0.0
        if main_py:
            base_bonus += 0.5
        if grammar_file:
            base_bonus += 0.5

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
        """Atualiza o nota.md do aluno - preserva a estrutura original."""
        nota_path = self.student_dir / "nota.md"
        if not nota_path.exists():
            print_flush(f"{Colors.YELLOW}⚠ nota.md não encontrado em {self.student_name}{Colors.END}")
            return

        with open(nota_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        new_lines = []
        test_index = 1

        for line in lines:
            if ("ponto:" in line.lower() or "Ponto:" in line) \
               and "## Nota Final:" not in line \
               and "Observação" not in line:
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
    print_flush(f"{Colors.BOLD}Corretor Automático - Atividade 08 (Emulação TAC){Colors.END}")
    print_flush(f"{Colors.CYAN}{'='*60}{Colors.END}")

    try:
        import pexpect  # noqa
        print_flush(f"{Colors.GREEN}✓ pexpect disponível{Colors.END}")
    except ImportError:
        print_flush(f"{Colors.YELLOW}⚠ pexpect não instalado (opcional){Colors.END}")

    javac_available = shutil.which('javac') is not None
    if not javac_available:
        print_flush(f"{Colors.YELLOW}⚠ javac não encontrado. Arquivos Java não serão compilados.{Colors.END}")
    else:
        print_flush(f"{Colors.GREEN}✓ javac disponível{Colors.END}")

    # --- Verifica ANTLR JAR (pasta atual ou pai) ---
    antlr_jar = base_dir / "antlr-4.13.2-complete.jar"
    if not antlr_jar.exists():
        antlr_jar = base_dir.parent / "antlr-4.13.2-complete.jar"
    if not antlr_jar.exists():
        print_flush(f"{Colors.RED}✗ ANTLR JAR não encontrado!{Colors.END}")
        print_flush(f"{Colors.YELLOW}  Coloque 'antlr-4.13.2-complete.jar' na pasta atual ou na pasta pai.{Colors.END}")
        return
    print_flush(f"{Colors.GREEN}✓ ANTLR JAR encontrado: {antlr_jar.name}{Colors.END}")

    # --- Verifica nota.md modelo ---
    nota_modelo = base_dir / "nota.md"
    if not nota_modelo.exists():
        print_flush(f"{Colors.RED}✗ nota.md não encontrado na pasta atual!{Colors.END}")
        return
    print_flush(f"{Colors.GREEN}✓ nota.md encontrado{Colors.END}")

    # --- Verifica pasta Alunos ---
    alunos_dir = base_dir / "Alunos"
    if not alunos_dir.exists():
        print_flush(f"{Colors.RED}✗ Pasta 'Alunos' não encontrada!{Colors.END}")
        return
    print_flush(f"{Colors.GREEN}✓ Pasta 'Alunos' encontrada{Colors.END}")

    students = [d for d in alunos_dir.iterdir()
                if d.is_dir() and not d.name.startswith('.')]
    if not students:
        print_flush(f"{Colors.YELLOW}Nenhum aluno encontrado na pasta Alunos.{Colors.END}")
        return

    print_flush(f"\nEncontrados {len(students)} alunos")
    print_flush(f"Timeout por teste: {Colors.BOLD}15 segundos{Colors.END}")
    print_flush(f"Critério: {Colors.BOLD}Generoso{Colors.END} - 1.0 por teste, 0.5 parcial, 0.3 falha, +bônus\n")

    # ============================================================
    # COPIA ANTLR JAR E NOTA.MD PARA CADA ALUNO
    # ============================================================
    print_flush(f"\n{Colors.BOLD}Copiando ANTLR JAR e nota.md...{Colors.END}")

    antlr_copiados = 0
    antlr_ja_tinha = 0
    nota_copiados = 0

    for i, sd in enumerate(students, 1):
        try:
            nome_curto = sd.name[:40] + "..." if len(sd.name) > 40 else sd.name

            # ANTLR JAR: só copia se não existir
            dest_antlr = sd / "antlr-4.13.2-complete.jar"
            if dest_antlr.exists():
                antlr_ja_tinha += 1
                antlr_status = f"{Colors.YELLOW}ANTLR✓{Colors.END}"
            else:
                shutil.copy(antlr_jar, dest_antlr)
                antlr_copiados += 1
                antlr_status = f"{Colors.GREEN}ANTLR+{Colors.END}"

            # nota.md: sempre sobrescreve
            shutil.copy(nota_modelo, sd / "nota.md")
            nota_copiados += 1
            nota_status = f"{Colors.GREEN}NOTA+{Colors.END}"

            print_flush(f"  [{i}/{len(students)}] {nome_curto} - {antlr_status} | {nota_status}")
        except Exception as e:
            print_flush(f"  [{i}/{len(students)}] {Colors.RED}✗ {e}{Colors.END}")

    print_flush(f"\n{Colors.GREEN}✓ Resumo:{Colors.END}")
    print_flush(f"  ANTLR: {antlr_copiados} copiados, {antlr_ja_tinha} já tinham")
    print_flush(f"  NOTA:  {nota_copiados} copiados (sobrescritos)")

    # ============================================================
    # AVALIAÇÃO
    # ============================================================
    print_flush(f"\n{Colors.BOLD}Iniciando correção...{Colors.END}")

    results = {}
    for i, student_dir in enumerate(students, 1):
        try:
            print_flush(f"\n[{i}/{len(students)}] ", end="")
            grader = TACGrader(student_dir)
            score = grader.grade()
            results[student_dir.name] = score
        except Exception as e:
            print_flush(f"{Colors.RED}Erro ao avaliar {student_dir.name}: {e}{Colors.END}")
            results[student_dir.name] = 0.0

    # ============================================================
    # GERA CSV
    # ============================================================
    csv_file = base_dir / "notas_finais.csv"
    with open(csv_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["Aluno", "Nota Final", "Status"])
        for aluno, score in sorted(results.items(), key=lambda x: x[1], reverse=True):
            status = "Aprovado" if score >= 5.0 else "Reprovado"
            writer.writerow([aluno, f"{score:.1f}", status])

    # ============================================================
    # RELATÓRIO FINAL
    # ============================================================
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