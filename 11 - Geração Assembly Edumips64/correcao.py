#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Corretor automático - Atividade 11 (MiniC -> Assembly do EduMIPS64)
"""
import csv
import difflib
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    CYAN = '\033[96m'
    BOLD = '\033[1m'
    END = '\033[0m'


# ================================================================
# CONFIGURAÇÕES
# ================================================================
PONTOS_GERACAO = 7.0
PONTOS_EXECUCAO = 3.0
NOTA_APROVACAO = 5.0

TESTES = [
    ('test1.c',  'Básico: printf com INT, IDENTIFIER e CHAR', 'valido'),
    ('test2.c',  'Expressões aritméticas: + - * / % e parênteses', 'valido'),
    ('test3.c',  'Controle de fluxo: while, if/else e %', 'valido'),
    ('test4.c',  'Chamada simples com parâmetros int e int', 'valido'),
    ('test5.c',  'Chamadas aninhadas e função com 5 parâmetros', 'valido'),
    ('test6.c',  'Recursão: fatorial e Fibonacci', 'valido'),
    ('test7.c',  'Estudo de caso da atividade (global, 5 parâmetros, if, while)', 'valido'),
    ('test8.c',  'Erro léxico (caractere inválido)', 'erro_lexico'),
    ('test9.c',  'Erro sintático (falta de ponto e vírgula)', 'erro_sintatico'),
    ('test10.c', 'Erro semântico (variável não declarada)', 'erro_semantico'),
]

TESTES_EXECUTADOS = ['test3.c', 'test5.c', 'test6.c']
EXECUTAR_NAO_PONTUADOS = True

TIMEOUT_COMPILADOR = int(os.environ.get('TIMEOUT_COMPILADOR', '30'))
TIMEOUT_TENTATIVA = int(os.environ.get('TIMEOUT_TENTATIVA', '20'))
TIMEOUT_EDUMIPS = int(os.environ.get('TIMEOUT_EDUMIPS', '30'))
TIMEOUT_ANTLR = int(os.environ.get('TIMEOUT_ANTLR', '30'))
JAVA = os.environ.get('JAVA', 'java')
EDUMIPS_JAR = os.environ.get('EDUMIPS_JAR', 'edumips64.jar')
EDUMIPS_CMD = os.environ.get('EDUMIPS_CMD')
ANTLR_JAR = os.environ.get('ANTLR_JAR', 'antlr-4.13.2-complete.jar')

PROGRAMA_AUTOTESTE = """; imprimir um valor inteiro
        .data
fmt:        .asciiz "%d\\n"
params:     .space 16

        .text
main:
        daddi   r1, r0, fmt
        daddi   r2, r0, 12345
        daddi   r3, r0, params
        sd      r1, 0(r3)
        sd      r2, 8(r3)
        daddi   r14, r0, params
        syscall 5
        syscall 0
"""

PSEUDO_SUSPEITAS = {'li', 'la', 'move', 'blt', 'bgt', 'ble', 'bge', 'bltu', 'bgtu',
                    'neg', 'not', 'abs', 'push', 'pop', 'mul', 'rem', 'remu'}

IGNORAR_DIRS = {'__pycache__', 'venv', '.venv', 'node_modules', '.git', 'saida_asm', '.idea',
                'testes', 'saidas'}
EXT_SAIDA = {'.s', '.asm', '.mips', '.txt', '.out', '.code', '.edu', '.tac', '.res', '.result'}

CONVERSORES_TAC = re.compile(
    r'(tac2mips|tac_to_edumips|tac_to_mips|tac2asm|gerador_mips|gerador_assembly|'
    r'generate_mips|mips_gen|MipsGenerator|EduMIPSGenerator|AssemblyGenerator|'
    r'EduMips64Generator|EduMIPS64Generator)',
    re.I)

SUFIXOS_ANTLR = ('Lexer', 'Parser', 'Listener', 'Visitor',
                 'BaseListener', 'BaseVisitor')
EXT_ANTLR = ('.py', '.java', '.js', '.ts', '.interp', '.tokens')


def print_flush(msg='', end='\n'):
    print(msg, end=end, flush=True)


# ================================================================
# DETECÇÃO DE ANTLR
# ================================================================
ANTLR_IMPORT_RE = re.compile(
    r'^\s*(?:import\s+antlr4\b|from\s+antlr4\b|from\s+antlr4\s|'
    r'import\s+org\.antlr\b|import\s+org\.antlr\.)',
    re.I | re.M
)


def aluno_usa_antlr(student_dir):
    jar_stem = Path(ANTLR_JAR).stem.lower()
    for f in Path(student_dir).rglob('*'):
        if not f.is_file():
            continue
        if any(p in IGNORAR_DIRS for p in f.relative_to(student_dir).parts):
            continue
        if f.suffix.lower() in ('.g', '.g4'):
            return True, f'gramática {f.name}'
        if f.name == ANTLR_JAR:
            return True, 'JAR do ANTLR presente'
        if f.suffix.lower() in ('.py', '.java', '.sh', '.txt', '.md', '.jar'):
            if f.suffix.lower() == '.jar':
                if jar_stem in f.name.lower():
                    return True, f'JAR {f.name}'
                continue
            try:
                txt = f.read_text(encoding='utf-8', errors='replace')
            except OSError:
                continue
            if ANTLR_IMPORT_RE.search(txt):
                return True, f'import antlr4 em {f.name}'
            if jar_stem in txt.lower():
                return True, f'referência ao ANTLR em {f.name}'
    return False, 'nenhum sinal de ANTLR'


def achar_gramaticas(student_dir):
    res = []
    for f in Path(student_dir).rglob('*'):
        if not f.is_file():
            continue
        if any(p in IGNORAR_DIRS for p in f.relative_to(student_dir).parts):
            continue
        if f.suffix.lower() in ('.g', '.g4'):
            res.append(f)
    return res


def apagar_gerados_antlr(pasta, prefixo):
    apagados = []
    for sufixo in SUFIXOS_ANTLR:
        for ext in EXT_ANTLR:
            alvo = pasta / f'{prefixo}{sufixo}{ext}'
            if alvo.exists():
                try:
                    alvo.unlink()
                    apagados.append(alvo.name)
                except OSError:
                    pass
    for ext in ('.interp', '.tokens'):
        alvo = pasta / f'{prefixo}{ext}'
        if alvo.exists():
            try:
                alvo.unlink()
                apagados.append(alvo.name)
            except OSError:
                pass
    return apagados


def recompilar_gramaticas(student_dir, antlr_jar):
    gramaticas = achar_gramaticas(student_dir)
    if not gramaticas:
        return False, [], 'sem gramática .g/.g4'
    recompiladas = []
    erros = []
    for g in gramaticas:
        pasta = g.parent
        prefixo = g.stem
        apagar_gerados_antlr(pasta, prefixo)
        try:
            r = subprocess.run(
                [JAVA, '-jar', str(antlr_jar), '-Dlanguage=Python3',
                 '-visitor', '-listener', g.name],
                cwd=pasta, capture_output=True, text=True, timeout=TIMEOUT_ANTLR,
                errors='replace')
            if r.returncode == 0:
                recompiladas.append(g.name)
            else:
                erros.append(f'{g.name}: {(r.stderr or r.stdout)[:120]}')
        except subprocess.TimeoutExpired:
            erros.append(f'{g.name}: timeout ({TIMEOUT_ANTLR}s)')
        except Exception as e:
            erros.append(f'{g.name}: {e}')
    if recompiladas and not erros:
        return True, recompiladas, f'recompiladas: {", ".join(recompiladas)}'
    if recompiladas and erros:
        return True, recompiladas, f'recompiladas: {", ".join(recompiladas)} | erros: {"; ".join(erros)}'
    return False, [], f'falha ao recompilar: {"; ".join(erros)}'


def tem_input_interativo(main_py):
    try:
        txt = Path(main_py).read_text(encoding='utf-8', errors='replace')
    except OSError:
        return False
    return re.search(r'\binput\s*\(', txt) is not None


def eh_conversor_tac(script):
    return CONVERSORES_TAC.search(script.stem) is not None


# ================================================================
# DETECÇÃO DE ASSEMBLY
# ================================================================
def parece_assembly(texto):
    if not texto or len(texto.strip()) < 10:
        return False
    tem_secao = re.search(r'^\s*\.(text|code)\b', texto, re.I | re.M) is not None
    tem_parada = re.search(r'\b(syscall\s+\d|halt|break)\b', texto, re.I) is not None
    return tem_secao and tem_parada


def extrair_assembly(texto):
    m = re.search(r'^\s*\.(data|text|code)\b', texto, re.I | re.M)
    if m:
        return texto[m.start():]
    return texto


def pseudo_instrucoes(asm):
    achadas = set()
    for linha in asm.splitlines():
        linha = linha.split(';')[0].split('#')[0].strip()
        linha = re.sub(r'^\w+:\s*', '', linha)
        if not linha or linha.startswith('.'):
            continue
        mn = linha.split()[0].lower()
        if mn in PSEUDO_SUSPEITAS:
            achadas.add(mn)
    return sorted(achadas)


ERRO_REGEX = re.compile(r'erro|error|inv[aá]lid|syntax|n[aã]o declar|undeclared|undefined|unexpected|'
                        r'sem[aâ]nt|sint[aá]t|l[eé]xic|illegal|unrecognized|token|falha|fail', re.I)


def mensagem_import_faltando(erro_txt):
    m = re.search(r"No module named '([^']+)'", erro_txt)
    if m:
        return f"arquivo {m.group(1)}.py não encontrado na entrega (o main.py precisa dele)"
    return None


# ================================================================
# SIMULADOR EDUMIPS64
# ================================================================
class EduMips:
    def __init__(self):
        if EDUMIPS_CMD:
            self.cmd = shlex.split(EDUMIPS_CMD)
        else:
            self.cmd = [JAVA, '-jar', str(Path(EDUMIPS_JAR).resolve()), '--headless']
        self.disponivel = False
        self.motivo = ''

    def executar(self, asm_texto):
        tmp = Path(tempfile.mkdtemp(prefix='edu_'))
        try:
            (tmp / 'prog.s').write_text(asm_texto, encoding='utf-8')
            try:
                r = subprocess.run(self.cmd, input='load prog.s\nrun\nexit\n', cwd=tmp,
                                   capture_output=True, text=True, timeout=TIMEOUT_EDUMIPS)
            except subprocess.TimeoutExpired:
                return False, [], f'Timeout ({TIMEOUT_EDUMIPS}s): possível laço infinito'
            except FileNotFoundError as e:
                return False, [], f'Não consegui executar o simulador: {e}'
            bruto = (r.stdout or '') + (r.stderr or '')
            return True, self.inteiros(bruto), bruto
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @staticmethod
    def inteiros(bruto):
        bruto = re.sub(r'edumips64 \[[A-Z]+\]\s*>\s?', '\n', bruto)
        valores = []
        for linha in bruto.splitlines():
            linha = linha.strip()
            if re.fullmatch(r'-?\d+', linha):
                valores.append(int(linha))
        return valores

    def autoteste(self):
        if not EDUMIPS_CMD and not Path(EDUMIPS_JAR).exists():
            self.motivo = f"arquivo '{EDUMIPS_JAR}' não encontrado (use EDUMIPS_JAR=/caminho/edumips64.jar)"
            return False
        if not EDUMIPS_CMD and shutil.which(JAVA) is None:
            self.motivo = f"'{JAVA}' não encontrado no PATH"
            return False
        ok, valores, bruto = self.executar(PROGRAMA_AUTOTESTE)
        if ok and valores == [12345]:
            self.disponivel = True
            return True
        resumo = bruto.strip().replace('\n', ' | ')[:300]
        self.motivo = f"o programa de teste deveria imprimir 12345, mas a saída foi: {resumo or '(vazia)'}"
        return False


def limpar_banner_edumips(bruto):
    linhas = []
    for linha in bruto.splitlines():
        if 'EduMIPS64 version' in linha:
            continue
        if linha.strip().startswith('edumips64 ['):
            continue
        if linha.strip() in ('', 'Goodbye!'):
            continue
        linhas.append(linha)
    return '\n'.join(linhas).strip()


# ================================================================
# CORREÇÃO DE UM ALUNO
# ================================================================
class AlunoGrader:
    AUXILIARES = ('lexer', 'parser', 'visitor', 'listener', 'generated', 'antlr', 'test_',
                  '_test', 'conftest', 'setup', '__init__', 'semantic', 'semantico', 'ast')
    PREFERIDOS = ('main', 'compil', 'run', 'exec', 'gera', 'build', 'todos', 'integr', 'minic')

    def __init__(self, student_dir, sim, antlr_jar=None, recompilar=True):
        self.dir = Path(student_dir)
        self.nome = self.dir.name
        self.sim = sim
        self.saida_asm = self.dir / 'saida_asm'
        self.antlr_jar = antlr_jar
        self.recompilar = recompilar
        self.antlr_msg = ''

    def arquivos(self):
        res = []
        for f in self.dir.rglob('*'):
            if f.is_file() and not any(p in IGNORAR_DIRS for p in f.relative_to(self.dir).parts):
                res.append(f)
        return res

    def candidatos(self):
        fs = self.arquivos()

        def pontos(f):
            n = f.stem.lower()
            p = 0
            if any(k in n for k in self.PREFERIDOS):
                p += 10
            if n == 'main':
                p += 5
            if eh_conversor_tac(f):
                p -= 50
            p -= len(f.relative_to(self.dir).parts)
            return -p

        sh = [f for f in fs if f.suffix == '.sh']
        py = [f for f in fs if f.suffix == '.py'
              and not any(a in f.stem.lower() for a in self.AUXILIARES)
              and not re.match(r'^[A-Z][A-Za-z0-9_]*(Lexer|Parser|Listener|Visitor|BaseListener|BaseVisitor)$', f.stem)]
        jar = [f for f in fs if f.suffix == '.jar' and f.name != ANTLR_JAR]
        cands = sorted(sh, key=pontos) + sorted(py, key=pontos) + sorted(jar, key=pontos)
        nao_conversores = [c for c in cands if not eh_conversor_tac(c)]
        return (nao_conversores + [c for c in cands if eh_conversor_tac(c)])[:10]

    @staticmethod
    def comando(script):
        if script.suffix == '.sh':
            return ['bash', str(script)]
        if script.suffix == '.jar':
            return [JAVA, '-jar', str(script)]
        return [sys.executable, str(script)]

    def snapshot(self):
        snap = {}
        for f in self.arquivos():
            try:
                snap[f] = f.stat().st_mtime_ns
            except OSError:
                pass
        return snap

    def env_pythonpath(self, cwd):
        partes = [str(cwd)]
        try:
            for sub in cwd.rglob('*'):
                if sub.is_dir() and '__pycache__' not in sub.parts:
                    partes.append(str(sub))
        except OSError:
            pass
        env = dict(os.environ)
        env['PYTHONPATH'] = os.pathsep.join(partes)
        return env

    def compilar(self, script, metodo, c_arquivo, timeout=None):
        cwd = script.parent
        destino = cwd / c_arquivo.name
        shutil.copy(c_arquivo, destino)
        antes = self.snapshot()
        cmd = self.comando(script)
        entrada = None
        if metodo == 'arg':
            cmd = cmd + [destino.name]
        elif metodo == 'arg2':
            # entrada + saída explícita (ex: Lucas Cerveira)
            saida_asm = cwd / (c_arquivo.stem + '.s')
            cmd = cmd + [destino.name, saida_asm.name]
        else:
            entrada = destino.read_text(encoding='utf-8', errors='replace')
        res = {'asm': None, 'rc': None, 'stdout': '', 'stderr': '', 'timeout': False, 'origem': ''}
        try:
            r = subprocess.run(cmd, cwd=cwd, input=entrada, capture_output=True, text=True,
                               timeout=(timeout or TIMEOUT_COMPILADOR), errors='replace',
                               env=self.env_pythonpath(cwd))
            res.update(rc=r.returncode, stdout=r.stdout or '', stderr=r.stderr or '')
        except subprocess.TimeoutExpired:
            res['timeout'] = True
        except Exception as e:
            res['stderr'] = str(e)

        novos = []
        for f, m in self.snapshot().items():
            if f == destino or f.suffix.lower() not in EXT_SAIDA:
                continue
            if antes.get(f) != m:
                novos.append(f)
        novos.sort(key=lambda f: (f.suffix.lower() not in ('.s', '.asm', '.mips'), f.name))
        for f in novos:
            try:
                txt = f.read_text(encoding='utf-8', errors='replace')
            except OSError:
                continue
            if parece_assembly(txt):
                res['asm'] = extrair_assembly(txt)
                res['origem'] = f'arquivo {f.name}'
                break
        if res['asm'] is None and parece_assembly(res['stdout']):
            res['asm'] = extrair_assembly(res['stdout'])
            res['origem'] = 'stdout'
        return res

    def descobrir(self, testes_validos):
        cands = self.candidatos()
        if not cands:
            return None, None, 'nenhum script (.sh/.py/.jar) encontrado'
        tentativas = []
        for script in cands:
            if script.suffix == '.py' and tem_input_interativo(script):
                tentativas.append(f'{script.name} (interativo — precisa de input())')
                continue
            # ordem: arg (1 arg) → arg2 (2 args, entrada + saída) → stdin
            metodos = ('arg', 'arg2', 'stdin') if script.suffix in ('.py', '.jar') else ('arg', 'stdin')
            for metodo in metodos:
                for t in testes_validos[:2]:
                    r = self.compilar(script, metodo, Path('Testes') / t,
                                      timeout=TIMEOUT_TENTATIVA)
                    if r['asm']:
                        return script, metodo, ''
                    msg = (r['stderr'] or r['stdout']).strip().splitlines()
                    if msg:
                        traduzido = mensagem_import_faltando(r['stderr'])
                        if traduzido:
                            tentativas.append(f'{script.name}/{metodo}: {traduzido}')
                        else:
                            tentativas.append(f'{script.name}/{metodo}: {msg[-1][:120]}')
                    if r['timeout']:
                        tentativas.append(f'{script.name}/{metodo}: timeout ({TIMEOUT_TENTATIVA}s)')
        return None, None, ('nenhum gerou Assembly. Tentativas:\n      ' +
                            '\n      '.join(tentativas[-10:]))

    def grade(self):
        print_flush(f"\n{Colors.CYAN}{'=' * 60}{Colors.END}")
        print_flush(f"{Colors.BOLD}Avaliando: {self.nome}{Colors.END}")
        print_flush(f"{Colors.CYAN}{'=' * 60}{Colors.END}")

        n_testes = len(TESTES)
        pts_ger = PONTOS_GERACAO / n_testes
        pts_exe = PONTOS_EXECUCAO / max(1, len(TESTES_EXECUTADOS))
        res = {}
        validos = [t for t, _, tipo in TESTES if tipo == 'valido']

        if not self.arquivos():
            print_flush(f"  {Colors.RED}✗ Pasta vazia (não entregou){Colors.END}")
            return self.fechar(res, 0.0, 0.0, 'não entregou')

        if self.recompilar and self.antlr_jar and self.antlr_jar.exists():
            usa, motivo = aluno_usa_antlr(self.dir)
            if usa:
                print_flush(f"  {Colors.CYAN}↻ Recompilando gramática ANTLR ({motivo})...{Colors.END}")
                ok, grams, msg = recompilar_gramaticas(self.dir, self.antlr_jar)
                if ok:
                    print_flush(f"    {Colors.GREEN}✓ {msg}{Colors.END}")
                    self.antlr_msg = msg
                else:
                    print_flush(f"    {Colors.YELLOW}⚠ {msg}{Colors.END}")
                    self.antlr_msg = msg
            else:
                print_flush(f"  {Colors.CYAN}ℹ Não usa ANTLR ({motivo}){Colors.END}")

        script, metodo, motivo = self.descobrir(validos)
        if script is None:
            print_flush(f"  {Colors.RED}✗ Não consegui executar o compilador:{Colors.END}")
            for linha in motivo.splitlines():
                print_flush(f"  {Colors.RED}{linha}{Colors.END}")
        else:
            rel = script.relative_to(self.dir)
            entrada = {'arg': 'argumento', 'arg2': 'argumento (entrada + saída)', 'stdin': 'stdin'}[metodo]
            print_flush(f"  Compilador: {rel} (entrada por {entrada})")

        self.saida_asm.mkdir(exist_ok=True)
        for velho in self.saida_asm.glob('*.s'):
            velho.unlink()

        asm_gerado = {}
        compilou = {}

        print_flush(f"\n{Colors.BOLD}Gerando Assembly...{Colors.END}")
        for arq, desc, tipo in TESTES:
            r = self.compilar(script, metodo, Path('Testes') / arq) if script else None
            compilou[arq] = r
            if r and r['asm']:
                asm_gerado[arq] = r['asm']
                (self.saida_asm / (Path(arq).stem + '.s')).write_text(r['asm'], encoding='utf-8')

        vivo = any(a in asm_gerado for a in validos)

        for arq, desc, tipo in TESTES:
            r = compilou[arq]
            d = {'ger': 0.0, 'ger_obs': '', 'exe': None, 'exe_obs': '', 'pontua_exe': arq in TESTES_EXECUTADOS}
            res[arq] = d
            print_flush(f"\n  {Colors.BOLD}{arq}{Colors.END} ({desc})")

            if tipo == 'valido':
                if r is None:
                    d['ger_obs'] = 'compilador não executou'
                elif r['timeout']:
                    d['ger_obs'] = f'timeout ({TIMEOUT_COMPILADOR}s) ao compilar'
                elif arq not in asm_gerado:
                    dica = (r['stderr'] or r['stdout']).strip().replace('\n', ' ')[:160]
                    d['ger_obs'] = 'nenhum Assembly gerado' + (f' ({dica})' if dica else '')
                else:
                    asm = asm_gerado[arq]
                    if not re.search(r'syscall\s+5', asm, re.I):
                        d['ger'] = pts_ger / 2
                        d['ger_obs'] = 'Assembly gerado, mas sem SYSCALL 5 (printf)'
                    else:
                        d['ger'] = pts_ger
                        d['ger_obs'] = 'Assembly gerado'
                    pseudos = pseudo_instrucoes(asm)
                    if pseudos:
                        d['ger_obs'] += f" (atenção: {', '.join(pseudos)} não existe(m) no EduMIPS64)"
                cor = Colors.GREEN if d['ger'] == pts_ger else (Colors.YELLOW if d['ger'] > 0 else Colors.RED)
                print_flush(f"    Geração: {cor}{d['ger']:.1f}/{pts_ger:.1f}{Colors.END} — {d['ger_obs']}")
            else:
                if r is None:
                    d['ger_obs'] = 'compilador não executou'
                elif arq in asm_gerado:
                    d['ger_obs'] = 'gerou Assembly para um programa com erro'
                elif not vivo:
                    d['ger_obs'] = 'o compilador não gera Assembly para nenhum programa válido'
                elif r['timeout']:
                    d['ger_obs'] = 'timeout'
                else:
                    msg = (r['stderr'] + '\n' + r['stdout'])
                    if r['rc'] not in (0, None) or ERRO_REGEX.search(msg):
                        d['ger'] = pts_ger
                        d['ger_obs'] = 'programa rejeitado, sem Assembly'
                    else:
                        d['ger'] = pts_ger / 2
                        d['ger_obs'] = 'sem Assembly, mas não informou o erro'
                cor = Colors.GREEN if d['ger'] == pts_ger else (Colors.YELLOW if d['ger'] > 0 else Colors.RED)
                print_flush(f"    Geração: {cor}{d['ger']:.1f}/{pts_ger:.1f}{Colors.END} — {d['ger_obs']}")

        print_flush(f"\n{Colors.BOLD}Executando no EduMIPS64...{Colors.END}")
        if not self.sim.disponivel:
            print_flush(f"  {Colors.YELLOW}⚠ Simulador indisponível — execução não avaliada "
                        f"(os .s estão em {self.saida_asm.name}/){Colors.END}")
        exec_pendente = not self.sim.disponivel
        for arq, desc, tipo in TESTES:
            if tipo != 'valido':
                continue
            d = res[arq]
            pontua = d['pontua_exe']
            if not (pontua or EXECUTAR_NAO_PONTUADOS):
                continue
            esperado = [int(x) for x in (Path('Gabaritos') / (Path(arq).stem + '.expected'))
                        .read_text().split()]
            rotulo = '' if pontua else ' (não pontua)'
            if arq not in asm_gerado:
                d['exe'] = 0.0 if pontua else None
                d['exe_obs'] = 'sem Assembly para executar'
                print_flush(f"  {arq}{rotulo}: {Colors.RED}sem Assembly{Colors.END}")
                continue
            if exec_pendente:
                d['exe'] = None
                d['exe_obs'] = 'execução a verificar manualmente'
                continue
            ok, obtido, bruto = self.sim.executar(asm_gerado[arq])
            if not ok:
                d['exe'] = 0.0 if pontua else None
                d['exe_obs'] = bruto
                print_flush(f"  {arq}{rotulo}: {Colors.RED}{bruto}{Colors.END}")
                continue
            if obtido == esperado:
                nota = pts_exe if pontua else None
                d['exe'] = nota
                d['exe_obs'] = f"saída correta {obtido}"
                print_flush(f"  {arq}{rotulo}: {Colors.GREEN}✓ saída correta {obtido}{Colors.END}")
            else:
                ratio = difflib.SequenceMatcher(None, esperado, obtido).ratio() if obtido else 0.0
                nota = pts_exe / 2 if (ratio >= 0.5 and pontua) else 0.0
                d['exe'] = nota if pontua else None
                trecho = limpar_banner_edumips(bruto).replace('\n', ' | ')[:200] if not obtido else ''
                d['exe_obs'] = (f"saída incorreta: obtido {obtido}, esperado {esperado}" if obtido
                                else f"o programa não imprimiu nada (esperado {esperado})") + \
                               (f" — simulador: {trecho}" if trecho else '')
                print_flush(f"  {arq}{rotulo}: {Colors.RED}✗ obtido {obtido or 'nada'}, esperado {esperado}{Colors.END}"
                            + (f"\n      simulador: {trecho}" if trecho else ''))

        geracao = sum(d['ger'] for d in res.values())
        execucao = sum((d['exe'] or 0.0) for a, d in res.items() if d['pontua_exe'])
        obs = 'execução pendente (simulador indisponível)' if exec_pendente else ''
        if self.antlr_msg and 'falha' in self.antlr_msg:
            obs += (' | ' if obs else '') + 'ANTLR: ' + self.antlr_msg
        return self.fechar(res, geracao, execucao, obs)

    def fechar(self, res, geracao, execucao, obs=''):
        final = min(10.0, geracao + execucao)
        print_flush(f"\n{Colors.BOLD}Geração: {geracao:.1f}/{PONTOS_GERACAO:.1f}   "
                    f"Execução: {execucao:.1f}/{PONTOS_EXECUCAO:.1f}   "
                    f"Nota final: {final:.1f}/10.0{Colors.END}" + (f"  [{obs}]" if obs else ''))
        self.atualizar_nota_md(res, geracao, execucao, final)
        return {'geracao': geracao, 'execucao': execucao, 'final': final, 'obs': obs}

    def atualizar_nota_md(self, res, geracao, execucao, final):
        caminho = self.dir / 'nota.md'
        if not caminho.exists():
            return
        linhas = caminho.read_text(encoding='utf-8').splitlines(keepends=True)
        out = []
        atual = None
        for linha in linhas:
            m = re.match(r'###\s+Teste\s+(\d+)', linha)
            if m:
                atual = f"test{m.group(1)}.c"
            low = linha.strip().lower()
            d = res.get(atual) if atual else None
            if low.startswith('ponto geração:') and d is not None:
                out.append(f"ponto geração: {d['ger']:.1f}" + (f" — {d['ger_obs']}" if d['ger_obs'] else '') + "\n")
            elif low.startswith('ponto execução:') and d is not None:
                if d['exe'] is None:
                    txt = f"— (não pontua) {d['exe_obs']}" if not d['pontua_exe'] and d['exe_obs'] \
                        else (f"— {d['exe_obs']}" if d['exe_obs'] else '—')
                    out.append(f"ponto execução: {txt}\n")
                else:
                    out.append(f"ponto execução: {d['exe']:.1f} — {d['exe_obs']}\n")
            elif '## Nota Final:' in linha:
                out.append(f"## Nota Final: {final:.1f}/10.0 "
                           f"(geração {geracao:.1f}/{PONTOS_GERACAO:.1f} + execução {execucao:.1f}/{PONTOS_EXECUCAO:.1f})\n")
            else:
                out.append(linha)
        caminho.write_text(''.join(out), encoding='utf-8')


# ================================================================
# nota.md (modelo)
# ================================================================
def gerar_nota_md(destino=Path('nota.md')):
    pts_ger = PONTOS_GERACAO / len(TESTES)
    pts_exe = PONTOS_EXECUCAO / max(1, len(TESTES_EXECUTADOS))
    p = ["# Trabalho 11 - Geração de Código Assembly do EduMIPS64\n"]
    for i, (arq, desc, tipo) in enumerate(TESTES, 1):
        codigo = (Path('Testes') / arq).read_text(encoding='utf-8').rstrip()
        p.append(f"### Teste {i} — {desc}\n\nEntrada ({arq}):\n\n```c\n{codigo}\n```\n")
        if tipo == 'valido':
            esp = (Path('Gabaritos') / (Path(arq).stem + '.expected')).read_text(encoding='utf-8').rstrip()
            p.append(f"Saída esperada ao executar o Assembly no EduMIPS64:\n\n```\n{esp}\n```\n")
            p.append(f"Geração ({pts_ger:.1f}):\n\nponto geração:\n")
            titulo = (f"Execução no EduMIPS64 ({pts_exe:.1f})" if arq in TESTES_EXECUTADOS
                      else "Execução no EduMIPS64 (informativo, não pontua)")
            p.append(f"{titulo}:\n\nponto execução:\n")
        else:
            p.append("O compilador deve rejeitar o programa: nenhum código intermediário nem Assembly deve ser gerado.\n")
            p.append(f"Geração ({pts_ger:.1f}):\n\nponto geração:\n")
    exec_lista = ', '.join(a.replace('.c', '') for a in TESTES_EXECUTADOS)
    p.append(f"""### Observação:

- A nota é geração ({PONTOS_GERACAO:.0f} pontos) + execução no EduMIPS64 ({PONTOS_EXECUCAO:.0f} pontos).
- Geração: {pts_ger:.1f} por teste. Nos testes válidos, o compilador deve gerar Assembly (com SYSCALL 5 para o printf); nos testes com erro, deve rejeitar o programa e não gerar Assembly.
- Execução: o Assembly gerado para {exec_lista} é executado no EduMIPS64 e a saída é comparada com a esperada ({pts_exe:.1f} por teste).
- Os demais testes válidos também são executados e aparecem aqui só como informação.
- Só vale Assembly que execute no EduMIPS64 (o simulador não tem pseudo-instruções como li, la e move).

## Nota Final:
""")
    destino.write_text('\n'.join(p), encoding='utf-8')
    print_flush(f"{Colors.GREEN}✓ {destino} gerado ({len(TESTES)} testes){Colors.END}")


# ================================================================
# MAIN
# ================================================================
def main():
    args = sys.argv[1:]
    base = Path.cwd()

    if '--gerar-nota-md' in args:
        gerar_nota_md()
        return

    print_flush(f"{Colors.CYAN}{'=' * 60}{Colors.END}")
    print_flush(f"{Colors.BOLD}Corretor Automático - Atividade 11 (MiniC → Assembly EduMIPS64){Colors.END}")
    print_flush(f"{Colors.CYAN}{'=' * 60}{Colors.END}")

    sim = EduMips()
    if sim.autoteste():
        print_flush(f"{Colors.GREEN}✓ EduMIPS64 headless funcionando ({' '.join(sim.cmd)}){Colors.END}")
    else:
        print_flush(f"{Colors.YELLOW}⚠ EduMIPS64 headless indisponível: {sim.motivo}{Colors.END}")
        print_flush("  A geração será corrigida normalmente; a execução ficará pendente "
                    "(os .s ficam em Alunos/<aluno>/saida_asm/).")
    if '--autoteste' in args:
        return

    nota_modelo = base / 'nota.md'
    if not nota_modelo.exists():
        print_flush(f"{Colors.RED}✗ nota.md não encontrado (crie com: python3 correcao.py --gerar-nota-md){Colors.END}")
        return
    for pasta in ('Alunos', 'Testes', 'Gabaritos'):
        if not (base / pasta).exists():
            print_flush(f"{Colors.RED}✗ Pasta '{pasta}' não encontrada!{Colors.END}")
            return
    faltando = [a for a, _, _ in TESTES if not (base / 'Testes' / a).exists()]
    if faltando:
        print_flush(f"{Colors.RED}✗ Faltam em Testes/: {', '.join(faltando)}{Colors.END}")
        return
    sem_gab = [a for a, _, t in TESTES if t == 'valido'
               and not (base / 'Gabaritos' / (Path(a).stem + '.expected')).exists()]
    if sem_gab:
        print_flush(f"{Colors.RED}✗ Faltam gabaritos para: {', '.join(sem_gab)}{Colors.END}")
        return
    print_flush(f"{Colors.GREEN}✓ nota.md, Alunos/, Testes/ ({len(TESTES)} testes) e Gabaritos/ encontrados{Colors.END}")

    filtro = None
    if '--aluno' in args:
        filtro = args[args.index('--aluno') + 1].lower()
    alunos = sorted(d for d in (base / 'Alunos').iterdir()
                    if d.is_dir() and not d.name.startswith('.')
                    and (filtro is None or filtro in d.name.lower()))
    if not alunos:
        print_flush(f"{Colors.YELLOW}Nenhum aluno encontrado.{Colors.END}")
        return

    print_flush(f"\nEncontrados {len(alunos)} alunos")
    print_flush(f"Nota: geração {PONTOS_GERACAO:.0f} + execução {PONTOS_EXECUCAO:.0f} "
                f"(executados: {', '.join(TESTES_EXECUTADOS)})")
    print_flush(f"Timeout do compilador: {TIMEOUT_COMPILADOR}s | tentativa: {TIMEOUT_TENTATIVA}s | "
                f"do EduMIPS64: {TIMEOUT_EDUMIPS}s")

    antlr_jar = base / ANTLR_JAR
    if not antlr_jar.exists():
        antlr_jar = base.parent / ANTLR_JAR
    antlr_disponivel = antlr_jar.exists() and '--sem-antlr' not in args
    recompilar = '--sem-recompilar' not in args
    if '--sem-antlr' in args:
        print_flush(f"{Colors.YELLOW}⚠ --sem-antlr: não vou copiar o ANTLR JAR{Colors.END}")
    elif antlr_disponivel:
        print_flush(f"{Colors.GREEN}✓ ANTLR JAR encontrado: {antlr_jar}{Colors.END}")
    else:
        print_flush(f"{Colors.YELLOW}⚠ ANTLR JAR não encontrado ({ANTLR_JAR}) — não será copiado{Colors.END}")
    if recompilar:
        print_flush(f"{Colors.GREEN}✓ Recompilação automática de gramática .g/.g4: ATIVADA{Colors.END}")
    else:
        print_flush(f"{Colors.YELLOW}⚠ --sem-recompilar: gramáticas .g/.g4 NÃO serão recompiladas{Colors.END}")

    print_flush(f"\n{Colors.BOLD}Detectando uso de ANTLR e copiando arquivos...{Colors.END}")
    antlr_copiados = 0
    antlr_ja_tinha = 0
    antlr_pulado = 0
    nota_copiados = 0

    for i, sd in enumerate(alunos, 1):
        try:
            nome = sd.name[:40] + '...' if len(sd.name) > 40 else sd.name
            status = []
            if antlr_disponivel:
                usa, motivo = aluno_usa_antlr(sd)
                if not usa:
                    antlr_pulado += 1
                    status.append(f"{Colors.CYAN}ANTLR(—){Colors.END}")
                else:
                    dest_antlr = sd / ANTLR_JAR
                    if dest_antlr.exists():
                        antlr_ja_tinha += 1
                        status.append(f"{Colors.YELLOW}ANTLR✓{Colors.END}")
                    else:
                        shutil.copy(antlr_jar, dest_antlr)
                        antlr_copiados += 1
                        status.append(f"{Colors.GREEN}ANTLR+{Colors.END}")
            shutil.copy(nota_modelo, sd / 'nota.md')
            nota_copiados += 1
            status.append(f"{Colors.GREEN}NOTA+{Colors.END}")
            print_flush(f"  [{i}/{len(alunos)}] {nome} - " + " | ".join(status))
        except Exception as e:
            print_flush(f"  [{i}/{len(alunos)}] {Colors.RED}✗ {e}{Colors.END}")

    if antlr_disponivel:
        print_flush(f"\n{Colors.GREEN}✓ Resumo cópia ANTLR:{Colors.END} "
                    f"{antlr_copiados} copiados | {antlr_ja_tinha} já tinham | "
                    f"{antlr_pulado} não usam (pulados)")
    print_flush(f"{Colors.GREEN}✓ nota.md:{Colors.END} {nota_copiados} copiados")

    print_flush(f"\n{Colors.BOLD}Iniciando correção...{Colors.END}")
    resultados = {}
    for i, sd in enumerate(alunos, 1):
        try:
            print_flush(f"\n[{i}/{len(alunos)}] ", end='')
            resultados[sd.name] = AlunoGrader(sd, sim, antlr_jar=antlr_jar,
                                             recompilar=recompilar).grade()
        except Exception as e:
            print_flush(f"{Colors.RED}Erro ao avaliar {sd.name}: {e}{Colors.END}")
            resultados[sd.name] = {'geracao': 0.0, 'execucao': 0.0, 'final': 0.0, 'obs': f'erro: {e}'}

    ordenados = sorted(resultados.items(), key=lambda kv: kv[1]['final'], reverse=True)
    csv_file = base / 'notas_finais.csv'
    with open(csv_file, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['Aluno', 'Geração', 'Execução', 'Nota Final', 'Status', 'Observação'])
        for nome, r in ordenados:
            w.writerow([nome, f"{r['geracao']:.1f}", f"{r['execucao']:.1f}", f"{r['final']:.1f}",
                        'Aprovado' if r['final'] >= NOTA_APROVACAO else 'Reprovado', r['obs']])

    print_flush(f"\n{Colors.CYAN}{'#' * 80}{Colors.END}")
    print_flush(f"{Colors.BOLD}RELATÓRIO FINAL{Colors.END}")
    print_flush(f"{Colors.CYAN}{'#' * 80}{Colors.END}\n")
    print_flush(f"{'ALUNO':<40} {'GER':<5} {'EXE':<5} {'NOTA':<6} {'STATUS':<10}")
    print_flush('-' * 70)
    for nome, r in ordenados:
        aprov = r['final'] >= NOTA_APROVACAO
        cor = Colors.GREEN if aprov else Colors.RED
        nm = nome[:38] + '..' if len(nome) > 40 else nome
        print_flush(f"{nm:<40} {r['geracao']:<5.1f} {r['execucao']:<5.1f} {r['final']:<6.1f} "
                    f"{cor}{'Aprovado' if aprov else 'Reprovado':<10}{Colors.END}"
                    + (f" {r['obs']}" if r['obs'] else ''))

    notas = [r['final'] for r in resultados.values()]
    print_flush(f"\n{Colors.BOLD}ESTATÍSTICAS{Colors.END}")
    print_flush(f"{'Média:':<40} {sum(notas) / len(notas):.1f}")
    print_flush(f"{'Maior nota:':<40} {max(notas):.1f}")
    print_flush(f"{'Menor nota:':<40} {min(notas):.1f}")
    ap = sum(1 for n in notas if n >= NOTA_APROVACAO)
    print_flush(f"{'Aprovados:':<40} {ap}/{len(notas)} ({ap / len(notas) * 100:.0f}%)")
    print_flush(f"\nCSV: {csv_file}")


if __name__ == '__main__':
    main()