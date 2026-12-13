# frota/views.py

from datetime import timedelta
from django.utils import timezone
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from .models import Veiculo, Departamento, Manutencao, Indisponibilidade, UltimaAtualizacao, ModeloVeiculo, Regional
from .forms import (
    DepartamentoForm, VeiculoForm, ManutencaoForm,
    IndisponibilidadeForm, ModeloVeiculoForm, RegionalForm
)


# --- Funções Auxiliares ---
def registrar_atualizacao():
    """Cria ou atualiza o registro de última atualização."""
    obj, created = UltimaAtualizacao.objects.get_or_create(pk=1)
    if not created:
        obj.save()


# --- Views Públicas ---
def index(request):
    """
    Exibe a página inicial com a lista de veículos e os filtros de pesquisa.
    """
    placa = request.GET.get('placa')
    depto_id = request.GET.get('departamento')
    status_selecionado = request.GET.get('status')
    regional_id = request.GET.get('regional')
    tipo_veiculo_selecionado = request.GET.get('tipo_veiculo')
    segmento_selecionado = request.GET.get('segmento')
    doc_selecionado = request.GET.get('doc')

    veiculos = Veiculo.objects.select_related(
        'departamento', 'modelo', 'regional', 'manutencao', 'indisponibilidade'
    ).all().order_by('prefixo')

    if placa:
        veiculos = veiculos.filter(placa__icontains=placa)

    if depto_id:
        veiculos = veiculos.filter(departamento_id=depto_id)

    if status_selecionado:
        veiculos = veiculos.filter(status=status_selecionado)

    if regional_id:
        veiculos = veiculos.filter(regional_id=regional_id)

    if tipo_veiculo_selecionado:
        veiculos = veiculos.filter(tipo_veiculo=tipo_veiculo_selecionado)

    if segmento_selecionado:
        veiculos = veiculos.filter(segmento=segmento_selecionado)

    if doc_selecionado:
        hoje = timezone.localdate()
        limite_30d = hoje + timedelta(days=30)
        if doc_selecionado == 'tac_alerta':
            veiculos = veiculos.filter(
                exige_tacografo=True
            ).filter(
                Q(vencimento_tacografo__isnull=True) | Q(vencimento_tacografo__lte=limite_30d)
            )
        elif doc_selecionado == 'aet_alerta':
            veiculos = veiculos.filter(
                exige_aet=True
            ).filter(
                Q(vencimento_aet__isnull=True) | Q(vencimento_aet__lte=limite_30d)
            )
        elif doc_selecionado == 'qualquer_alerta':
            veiculos = veiculos.filter(
                (Q(exige_tacografo=True) & (Q(vencimento_tacografo__isnull=True) | Q(vencimento_tacografo__lte=limite_30d))) |
                (Q(exige_aet=True) & (Q(vencimento_aet__isnull=True) | Q(vencimento_aet__lte=limite_30d)))
            )

    departamentos = Departamento.objects.all().order_by('sigla')
    regionais = Regional.objects.all().order_by('sigla')
    status_choices = Veiculo.STATUS_CHOICES
    tipo_veiculo_choices = Veiculo.TIPO_VEICULO_CHOICES
    segmento_choices = Veiculo.SEGMENTO_CHOICES
    ultima_atualizacao = UltimaAtualizacao.objects.first()

    context = {
        'veiculos': veiculos,
        'departamentos': departamentos,
        'regionais': regionais,
        'status_choices': status_choices,
        'tipo_veiculo_choices': tipo_veiculo_choices,
        'segmento_choices': segmento_choices,
        'ultima_atualizacao': ultima_atualizacao,
        'depto_id_selecionado': int(depto_id) if depto_id else None,
        'status_selecionado': status_selecionado,
        'regional_id_selecionado': int(regional_id) if regional_id else None,
        'tipo_veiculo_selecionado': tipo_veiculo_selecionado,
        'segmento_selecionado': segmento_selecionado,
        'doc_selecionado': doc_selecionado,
    }
    return render(request, 'frota/index.html', context)


# --- Views do Painel Admin ---
@login_required
def admin_panel(request):
    ultima_atualizacao = UltimaAtualizacao.objects.first()
    return render(request, 'frota/admin_panel.html', {'ultima_atualizacao': ultima_atualizacao})


@login_required
def gerenciar_departamentos(request):
    if request.method == 'POST':
        form = DepartamentoForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Departamento cadastrado com sucesso!')
            return redirect('gerenciar_departamentos')
        else:
            messages.error(request, 'Erro ao cadastrar. Verifique os dados.')
    else:
        form = DepartamentoForm()

    pesquisa = request.GET.get('pesquisa')
    departamentos = Departamento.objects.all().order_by('nome')
    if pesquisa:
        departamentos = departamentos.filter(Q(nome__icontains=pesquisa) | Q(sigla__icontains=pesquisa))

    ultima_atualizacao = UltimaAtualizacao.objects.first()
    context = {
        'form': form,
        'departamentos': departamentos,
        'ultima_atualizacao': ultima_atualizacao
    }
    return render(request, 'frota/departamentos.html', context)


@login_required
def editar_departamento(request, id):
    depto = get_object_or_404(Departamento, id=id)
    if request.method == 'POST':
        form = DepartamentoForm(request.POST, instance=depto)
        if form.is_valid():
            form.save()
            messages.success(request, 'Departamento atualizado com sucesso!')
            return redirect('gerenciar_departamentos')
    return redirect('gerenciar_departamentos')


@login_required
def excluir_departamento(request, id):
    depto = get_object_or_404(Departamento, id=id)
    if depto.veiculos.exists():
        messages.error(request, 'Não é possível excluir um departamento que possui veículos associados.')
    else:
        depto.delete()
        messages.success(request, 'Departamento excluído com sucesso!')
    return redirect('gerenciar_departamentos')


@login_required
def gerenciar_veiculos(request):
    if request.method == 'POST':
        form = VeiculoForm(request.POST)
        if form.is_valid():
            form.save()
            registrar_atualizacao()
            messages.success(request, 'Veículo cadastrado com sucesso!')
            return redirect('gerenciar_veiculos')
        else:
            messages.error(request, 'Erro ao cadastrar. Verifique os dados (placa e prefixo não podem ser duplicados).')
    else:
        form = VeiculoForm()

    status_selecionado = request.GET.get('status')
    placa = request.GET.get('placa')
    veiculos = Veiculo.objects.select_related('departamento', 'modelo', 'regional').all().order_by('prefixo')

    if placa:
        veiculos = veiculos.filter(placa__icontains=placa)

    if status_selecionado:
        veiculos = veiculos.filter(status=status_selecionado)

    departamentos = Departamento.objects.all()
    modelos = ModeloVeiculo.objects.all()
    regionais = Regional.objects.all()
    tipo_veiculo_choices = Veiculo.TIPO_VEICULO_CHOICES
    status_choices = Veiculo.STATUS_CHOICES
    segmento_choices = Veiculo.SEGMENTO_CHOICES
    ultima_atualizacao = UltimaAtualizacao.objects.first()

    context = {
        'form': form,
        'veiculos': veiculos,
        'departamentos': departamentos,
        'modelos': modelos,
        'regionais': regionais,
        'status_choices': status_choices,
        'tipo_veiculo_choices': tipo_veiculo_choices,
        'segmento_choices': segmento_choices,
        'ultima_atualizacao': ultima_atualizacao,
        'status_selecionado': status_selecionado,
    }
    return render(request, 'frota/lista_veiculos.html', context)


@login_required
def editar_veiculo(request, id):
    veiculo = get_object_or_404(Veiculo, id=id)
    if request.method == 'POST':
        form = VeiculoForm(request.POST, instance=veiculo)
        if form.is_valid():
            form.save()
            registrar_atualizacao()
            messages.success(request, 'Veículo atualizado com sucesso!')
            return redirect('gerenciar_veiculos')
        else:
            messages.error(request, 'Erro ao atualizar veículo. Verifique os dados informados.')
    return redirect('gerenciar_veiculos')


@login_required
def excluir_veiculo(request, id):
    veiculo = get_object_or_404(Veiculo, id=id)
    veiculo.delete()
    registrar_atualizacao()
    messages.success(request, 'Veículo excluído com sucesso!')
    return redirect('gerenciar_veiculos')


@login_required
def gerenciar_manutencao(request, id):
    veiculo = get_object_or_404(Veiculo, id=id)

    if veiculo.status == 'Indisponível':
        messages.error(request, 'O veículo está indisponível. Finalize a indisponibilidade primeiro.')
        return redirect('gerenciar_veiculos')

    manutencao_instance = getattr(veiculo, 'manutencao', None)

    if request.method == 'POST':
        form = ManutencaoForm(request.POST, instance=manutencao_instance)
        if form.is_valid():
            manutencao = form.save(commit=False)
            manutencao.veiculo = veiculo
            manutencao.save()
            veiculo.status = 'Em Manutenção'
            veiculo.save()
            registrar_atualizacao()
            messages.success(request, 'Informações de manutenção salvas com sucesso!')
            return redirect('gerenciar_veiculos')
    return redirect('gerenciar_veiculos')


@login_required
def concluir_manutencao(request, id):
    veiculo = get_object_or_404(Veiculo, id=id)
    if hasattr(veiculo, 'manutencao'):
        veiculo.manutencao.delete()
        veiculo.status = 'Disponível'
        veiculo.save()
        registrar_atualizacao()
        messages.success(request, f'Manutenção do veículo {veiculo.placa} concluída.')
    return redirect('gerenciar_veiculos')


@login_required
def gerenciar_indisponibilidade(request, id):
    veiculo = get_object_or_404(Veiculo, id=id)

    if veiculo.status == 'Em Manutenção':
        messages.error(request, 'O veículo está em manutenção. Finalize a manutenção primeiro.')
        return redirect('gerenciar_veiculos')

    indisponibilidade_instance = getattr(veiculo, 'indisponibilidade', None)

    if request.method == 'POST':
        form = IndisponibilidadeForm(request.POST, instance=indisponibilidade_instance)
        if form.is_valid():
            indisponibilidade = form.save(commit=False)
            indisponibilidade.veiculo = veiculo
            indisponibilidade.save()
            veiculo.status = 'Indisponível'
            veiculo.save()
            registrar_atualizacao()
            messages.success(request, 'Status de indisponibilidade salvo com sucesso!')
            return redirect('gerenciar_veiculos')
    return redirect('gerenciar_veiculos')


@login_required
def tornar_disponivel(request, id):
    veiculo = get_object_or_404(Veiculo, id=id)
    if hasattr(veiculo, 'indisponibilidade'):
        veiculo.indisponibilidade.delete()
        veiculo.status = 'Disponível'
        veiculo.save()
        registrar_atualizacao()
        messages.success(request, f'Veículo {veiculo.placa} agora está disponível.')
    return redirect('gerenciar_veiculos')


@login_required
def gerenciar_modelos(request):
    if request.method == 'POST':
        form = ModeloVeiculoForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Modelo cadastrado com sucesso!')
            return redirect('gerenciar_modelos')
        else:
            messages.error(request, 'Erro ao cadastrar. O modelo já pode existir.')
    else:
        form = ModeloVeiculoForm()

    pesquisa = request.GET.get('pesquisa')
    modelos = ModeloVeiculo.objects.all().order_by('nome')
    if pesquisa:
        modelos = modelos.filter(nome__icontains=pesquisa)

    context = {
        'form': form,
        'modelos': modelos,
        'ultima_atualizacao': UltimaAtualizacao.objects.first()
    }
    return render(request, 'frota/modelos.html', context)


@login_required
def editar_modelo(request, id):
    modelo = get_object_or_404(ModeloVeiculo, id=id)
    if request.method == 'POST':
        form = ModeloVeiculoForm(request.POST, instance=modelo)
        if form.is_valid():
            form.save()
            messages.success(request, 'Modelo atualizado com sucesso!')
            return redirect('gerenciar_modelos')
    return redirect('gerenciar_modelos')


@login_required
def excluir_modelo(request, id):
    modelo = get_object_or_404(ModeloVeiculo, id=id)
    if modelo.veiculos.exists():
        messages.error(request, 'Não é possível excluir um modelo que possui veículos associados.')
    else:
        modelo.delete()
        messages.success(request, 'Modelo excluído com sucesso!')
    return redirect('gerenciar_modelos')


@login_required
def gerenciar_regionais(request):
    if request.method == 'POST':
        form = RegionalForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Regional cadastrada com sucesso!')
            return redirect('gerenciar_regionais')
        else:
            messages.error(request, 'Erro ao cadastrar. Verifique se a sigla já existe.')
    else:
        form = RegionalForm()

    pesquisa = request.GET.get('pesquisa')
    regionais = Regional.objects.all().order_by('nome')
    if pesquisa:
        regionais = regionais.filter(Q(nome__icontains=pesquisa) | Q(sigla__icontains=pesquisa))

    ultima_atualizacao = UltimaAtualizacao.objects.first()
    context = {
        'form': form,
        'regionais': regionais,
        'ultima_atualizacao': ultima_atualizacao
    }
    return render(request, 'frota/regionais.html', context)


@login_required
def editar_regional(request, id):
    regional = get_object_or_404(Regional, id=id)
    if request.method == 'POST':
        form = RegionalForm(request.POST, instance=regional)
        if form.is_valid():
            form.save()
            messages.success(request, 'Regional atualizada com sucesso!')
            return redirect('gerenciar_regionais')
    return redirect('gerenciar_regionais')


@login_required
def excluir_regional(request, id):
    regional = get_object_or_404(Regional, id=id)
    if regional.veiculos.exists():
        messages.error(request, f'Não é possível excluir a regional "{regional.sigla}" pois ela possui veículos associados.')
    else:
        regional.delete()
        messages.success(request, 'Regional excluída com sucesso!')
    return redirect('gerenciar_regionais')