# Configurando o ambiente (versão linux)

### 1. Criar Variável de ambiente

```
python3 -m venv venv
```

### 2. Ativar variável de ambiente

```
source venv/bin/activate
```

### 3. Atualizar o pip

```
pip install update
```

### 4. Instalar as ferramentas Antlr

```
pip install antlr4-tools
```

### 5. Instalar o runtime

```
pip install antlr4-python3-runtime
```

---

# Orientações

Cada atividade possui seu próprio corretor, coloque os trabalhos de cada aluno dentro da pasta Alunos.

Certifique-se que a atividade desses alunos não estão em sub pastas, exe: `Alunos/nome-do-aluno/nome-do-aluno/main.py`. O ideal é `Alunos/nome-do-aluno/main.py`.

Atente-se também as permissões dos arquivos dos alunos, tem aluno que envia arquivo bloqueado.

É só usar um:

```
chmod 755 nome-do-arquivo
```

---

# Executando o corretor

Lembre-se de sempre ativar a variável de ambiente antes de rodar o corretor:

```
source venv/bin/activate
```

Para rodar o corretor é só usar o seguinte comando:

```
python3 corretor.py
```

---

### 7. Conversor de MD para HTML

[https://markdowntohtml.com/](https://)

OBS: Certifique-se de deixar o antlr-4.13.2-complete.jar no caminho principal, o root.
