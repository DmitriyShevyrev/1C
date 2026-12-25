# -*- coding: utf-8 -*-
"""ЛР 6. Сборка из ЛР5_готово.dt в новой файловой базе 1С 8.5.1.1150.
Windows, Python 3.9+ без внешних библиотек. Положите оба файла в одну папку.
Запуск: py -3 LR6.py
Если путь не найден, выберите исполняемый файл своей учебной 1С.
Не используйте результат для реального учёта. Все пять пользователей без пароля.
"""
import hashlib, os, re, shutil, subprocess, sys, tempfile, uuid
from pathlib import Path
from xml.etree import ElementTree as ET

BASE = Path(__file__).resolve().parent
HASH = '32b12d166c72a2336c107e965553baf49af87a02253260e98a55738b48009cbc'
ADMIN, SALE, TECH, BOOK, DIR = ROLES = ('Администратор','ПродавецКассир','Мастер','Бухгалтер','Директор')
def label(r):
    return 'Продавец-Кассир' if r == SALE else r

def access(r, kind, name):
    """Права в формате выгрузки Конфигуратора. У администратора включены все по умолчанию."""
    if r == ADMIN:
        return ''
    if kind == 'Configuration':
        return 'ThinClient ThickClient MainWindowModeNormal SaveUserData Output'
    full = r in (BOOK, DIR)
    if kind == 'Subsystem':
        if full or name == 'Предприятие' or name in {SALE:['Торговля','Бухгалтерия'],TECH:['ОказаниеУслуг']}[r]:
            return 'View'
    if kind in ('Catalog','ChartOfCalculationTypes'):
        if full or name in 'Склады ЕдиницыИзмерения Номенклатура сотрудники должности Скидки нашаорганизация клиенты'.split():
            edit = r == BOOK or name == 'клиенты' and r in (SALE,TECH)
            return 'Read View InputByString' + (' Insert Update InteractiveInsert Edit InteractiveSetDeletionMark InteractiveClearDeletionMark' if edit else '')
    if kind == 'Document':
        work = {SALE:['Товарный_чек','Приходный_кассовый_ордер'], TECH:['Оказание_услуг'],
                BOOK:['ПриходнаяНакладная','Приходный_кассовый_ордер','Расходный_кассовый_ордер','НачисленияСотрудникам'],DIR:[]}
        if name in work[r]:
            return ('Read View InputByString Insert Update Posting UndoPosting InteractiveInsert Edit '
                    'InteractiveSetDeletionMark InteractiveClearDeletionMark InteractivePosting '
                    'InteractivePostingRegular InteractiveUndoPosting InteractiveChangeOfPosted')
        if full or r == SALE and name == 'Оказание_услуг':
            return 'Read View InputByString'
    if kind == 'Report':
        if full or name in ('ПрайсЛист','ОстаткиНоменклатуры'):
            return 'Use View'
    if kind == 'InformationRegister':
        if r == BOOK:
            return 'Read View Update Edit'
        if full or name == 'ЦеныПродажи' or r == TECH and name == 'ЦеныПрихода':
            return 'Read View'
    if kind in ('CalculationRegister','AccumulationRegister'):
        movement = {SALE:['Остатки_номенклатуры','Продажи','Денежные_средства'],
                    TECH:['Остатки_номенклатуры','ОказанныеУслуги'],
                    BOOK:['Остатки_номенклатуры','Денежные_средства','Начисления'],DIR:[]}
        if name in movement[r]:
            return 'Read View Update'
        if full:
            return 'Read View'
    return ''

def write(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.suffix == '.xml':
        ET.fromstring(data)
    p.write_text(data, encoding='utf-8-sig')

def metadata(folder, bootstrap=False):
    cfg = folder/'Configuration.xml'
    raw = cfg.read_text(encoding='utf-8-sig')
    root = ET.fromstring(raw)
    v = root.attrib['version']
    obj = root.find('{*}Configuration')
    config = obj.findtext('{*}Properties/{*}Name')
    children = [(a.tag.split('}')[-1],a.text) for a in obj.find('{*}ChildObjects')]
    if config.lower() != 'тест1' or any(k=='Role' for k,n in children):
        raise ValueError('Ожидалась исходная тест1 без ролей.')
    if not {('Report','ДиаграммаНачислений'),('Document','Товарный_чек'),('CalculationRegister','Начисления')} <= set(children):
        raise ValueError('Состав ЛР5 не совпал.')
    header = raw[:raw.index('<Configuration ')]
    def meta(kind, name, extra=''):
        uid = uuid.uuid5(uuid.NAMESPACE_URL,'LR6/'+kind+'/'+name)
        return header+f'''<{kind} uuid="{uid}"><Properties><Name>{name}</Name>
<Synonym><v8:item><v8:lang>ru</v8:lang><v8:content>{label(name)}</v8:content></v8:item></Synonym>
<Comment/>{extra}</Properties></{kind}></MetaDataObject>'''
    insert = ''.join(f'<Role>{r}</Role>\n' for r in ROLES)
    for r in ROLES:
        write(folder/'Roles'/(r+'.xml'),meta('Role',r))
        xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<Rights xmlns="http://v8.1c.ru/8.2/roles" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:type="Rights" version="{v}">
<setForNewObjects>{str(r==ADMIN).lower()}</setForNewObjects>
<setForAttributesByDefault>true</setForAttributesByDefault>
<independentRightsOfChildObjects>false</independentRightsOfChildObjects>'''
        for kind,name in [('Configuration',config)] + children:
            rights = access(r,kind,name)
            if rights:
                xml += f'\n<object><name>{kind}.{name}</name>'
                for right in rights.split():
                    xml += f'<right><name>{right}</name><value>true</value></right>'
                xml += '</object>'
        write(folder/'Roles'/r/'Ext/Rights.xml',xml+'\n</Rights>')
    home = folder/'Ext/HomePageWorkArea.xml'
    write(home,f'''<?xml version="1.0" encoding="UTF-8"?>
<HomePageWorkArea xmlns="http://v8.1c.ru/8.3/xcf/extrnprops" xmlns:xr="http://v8.1c.ru/8.3/xcf/readable" version="{v}">
<WorkingAreaTemplate>OneColumn</WorkingAreaTemplate>
<Column><Item><Form>Report.ДиаграммаНачислений.Form.ФормаОтчета</Form><Height>20</Height>
<Visibility><xr:Common>false</xr:Common><xr:Value name="Role.Бухгалтер">true</xr:Value></Visibility>
</Item></Column></HomePageWorkArea>''')
    if bootstrap:
        module = 'ЛР6СозданиеПользователей'
        insert += '<CommonModule>'+module+'</CommonModule>\n'
        write(folder/'CommonModules'/(module+'.xml'),meta('CommonModule',module,'''
<Global>false</Global><ClientManagedApplication>false</ClientManagedApplication>
<Server>true</Server><ExternalConnection>false</ExternalConnection>
<ClientOrdinaryApplication>false</ClientOrdinaryApplication><ServerCall>true</ServerCall>
<Privileged>false</Privileged><ReturnValuesReuse>DontUse</ReturnValuesReuse>'''))
        write(folder/'CommonModules'/module/'Ext/Module.bsl',SERVER)
        app = folder/'Ext/ManagedApplicationModule.bsl'
        old = app.read_text(encoding='utf-8-sig') if app.exists() else ''
        if re.search('ПриНачалеРаботыСистемы',old,re.I):
            raise ValueError('Уже есть обработчик запуска. Сборка остановлена.')
        write(app,old+'\n'+CLIENT)
    if '<CommonModule>' not in raw:
        raise ValueError('Нет общих модулей ЛР5.')
    write(cfg,raw.replace('<CommonModule>',insert+'<CommonModule>',1))
    (folder/'ConfigDumpInfo.xml').unlink(missing_ok=True)

SERVER = '''Процедура Создать() Экспорт
    Если ПользователиИнформационнойБазы.ПолучитьПользователей().Количество() <> 0 Тогда
        ВызватьИсключение "В базе уже есть пользователи";
    КонецЕсли;
    Список = Новый Соответствие;
''' + ''.join(f'    Список.Вставить("{r}", "{label(r)}");\n' for r in ROLES) + '''
    Для Каждого ИмяРоли Из СтрРазделить("''' + ','.join(ROLES) + '''", ",") Цикл
        РольИБ = Метаданные.Роли.Найти(ИмяРоли);
        Если РольИБ = Неопределено Тогда
            ВызватьИсключение "Не найдена роль " + ИмяРоли;
        КонецЕсли;
        ПользовательИБ = ПользователиИнформационнойБазы.СоздатьПользователя();
        ПользовательИБ.Имя = Список.Получить(ИмяРоли);
        ПользовательИБ.ПолноеИмя = ПользовательИБ.Имя;
        ПользовательИБ.АутентификацияСтандартная = Истина;
        ПользовательИБ.ПоказыватьВСпискеВыбора = Истина;
        ПользовательИБ.Роли.Добавить(РольИБ);
        ПользовательИБ.Записать();
    КонецЦикла;
    Для Каждого Пара Из Список Цикл
        УчетнаяЗапись = ПользователиИнформационнойБазы.НайтиПоИмени(Пара.Значение);
        Если УчетнаяЗапись = Неопределено Тогда
            ВызватьИсключение "Нет пользователя " + Пара.Значение;
        КонецЕсли;
        Если УчетнаяЗапись.Роли.Количество() <> 1 Или Не УчетнаяЗапись.Роли.Содержит(Метаданные.Роли.Найти(Пара.Ключ)) Тогда
            ВызватьИсключение "Ошибка назначения роли " + Пара.Ключ;
        КонецЕсли;
    КонецЦикла;
КонецПроцедуры
'''
CLIENT = '''Процедура ПриНачалеРаботыСистемы()
    Если ПараметрЗапуска = "LR6_SETUP" Тогда
        ЛР6СозданиеПользователей.Создать();
        ЗавершитьРаботуСистемы(Ложь);
    КонецЕсли;
КонецПроцедуры
'''

def select_file(title, mask):
    from tkinter import Tk, filedialog
    root = Tk()
    root.withdraw()
    try:
        path = filedialog.askopenfilename(title=title,filetypes=[(mask,mask)])
        if not path:
            raise RuntimeError('Выбор отменён.')
        return Path(path)
    finally:
        root.destroy()

def build(exe, src):
    if hashlib.sha256(src.read_bytes()).hexdigest() != HASH:
        raise ValueError('Нужен ЛР5_готово.dt из коммита 20fe34a репозитория DmitriyShevyrev/1C.')
    work = Path(tempfile.mkdtemp(prefix='LR6_',dir=BASE))
    print('Папка сборки:', work,flush=True)
    db = work/'Base'
    db.mkdir()
    original, prep, clean = [work/x for x in ('Original','Setup','Final')]
    original.mkdir()
    def run(i, description, *args, admin=False, mode='DESIGNER'):
        print(i,description,flush=True)
        log = work/(str(i)+'.log')
        if mode == 'CREATEINFOBASE':
            # 1С читает File="путь"; напрямую. list2cmdline экранирует вложенные кавычки.
            cmd = (subprocess.list2cmdline([str(exe),mode]) + f' File="{db}"; '
                   + subprocess.list2cmdline(['/Out',str(log)]))
        else:
            cmd = [str(exe),mode,'/F',str(db)]
            if admin:
                cmd.extend(['/N',ADMIN])
            cmd += [str(x) for x in args]+['/Out',str(log),'/DisableStartupMessages','/DisableStartupDialogs']
        p = subprocess.run(cmd,cwd=work)
        if p.returncode:
            raise RuntimeError(f'Код 1С {p.returncode}. Проверь {log}')
    run(1,'Создаю отдельную файловую базу',mode='CREATEINFOBASE')
    if not (db/'1Cv8.1CD').is_file():
        raise RuntimeError('1С не создала файл новой базы. Проверь 1.log')
    run(2,'Загружаю ЛР5 в новую базу','/RestoreIB',src)
    run(3,'Выгружаю метаданные','/DumpConfigToFiles',original,'-Format','Hierarchical')
    for folder in (prep, clean):
        shutil.copytree(original,folder)
        metadata(folder,folder==prep)
    marker = work/'users-ok.txt'
    server = prep/'CommonModules/ЛР6СозданиеПользователей/Ext/Module.bsl'
    data = server.read_text(encoding='utf-8-sig')
    write(server,data.replace('КонецПроцедуры','''    Подтверждение = Новый ТекстовыйДокумент;
    Подтверждение.УстановитьТекст("LR6_OK");
    Подтверждение.Записать("'''+str(marker)+'''", КодировкаТекста.UTF8);
КонецПроцедуры'''))
    run(4,'Загружаю роли и начальную страницу','/LoadConfigFromFiles',prep)
    run(5,'Обновляю новую базу','/UpdateDBCfg')
    run(6,'Создаю пользователей. Дождись закрытия окна 1С.','/C','LR6_SETUP',mode='ENTERPRISE')
    if not marker.exists() or marker.read_text(encoding='utf-8-sig').strip()!='LR6_OK':
        raise RuntimeError('Не получено подтверждение пяти ролей. См. 6.log. Итоговая выгрузка отменена.')
    run(7,'Убираю служебный код','/LoadConfigFromFiles',clean,admin=True)
    run(8,'Обновляю базу от имени администратора','/UpdateDBCfg',admin=True)
    audit = work/'Audit'
    audit.mkdir()
    run(9,'Повторно выгружаю метаданные для проверки','/DumpConfigToFiles',audit,'-Format','Hierarchical',admin=True)
    actual = ET.parse(audit/'Configuration.xml')
    if {r.text for r in actual.findall('.//{*}ChildObjects/{*}Role')} != set(ROLES):
        raise ValueError('Проверка состава ролей не пройдена.')
    if 'ЛР6СозданиеПользователей' in (audit/'Configuration.xml').read_text(encoding='utf-8-sig'):
        raise ValueError('Временный модуль остался в базе.')
    app = audit/'Ext/ManagedApplicationModule.bsl'
    if app.exists() and 'LR6_SETUP' in app.read_text(encoding='utf-8-sig'):
        raise ValueError('Временный обработчик остался в базе.')
    page = (audit/'Ext/HomePageWorkArea.xml').read_text(encoding='utf-8-sig')
    if 'Report.ДиаграммаНачислений.Form.ФормаОтчета' not in page or 'Role.Бухгалтер' not in page:
        raise ValueError('Проверь начальную страницу.')
    for r in ROLES:
        rights = ET.parse(audit/'Roles'/r/'Ext/Rights.xml')
        if rights.findtext('{*}setForNewObjects') != str(r==ADMIN).lower():
            raise ValueError('Проверь права роли '+r)
    out = work/'ЛР6_готово.dt'
    run(10,'Выгружаю ЛР6','/DumpIB',out,admin=True)
    if not out.is_file() or out.stat().st_size < 1024:
        raise RuntimeError('Выгрузка не создана.')
    print('Файл:',out)
    print('Для проверки добавь в список 1С существующую базу:',db)
    print('Вход: Бухгалтер, пароль пустой. На главной нажми Сформировать.')
    print('Проверь по очереди доступ продавца к чеку, мастера к услугам и режим чтения директора.')
    return out

if __name__ == '__main__':
    try:
        if os.name != 'nt':
            raise RuntimeError('Запусти в Windows с установленной учебной 1С 8.5.1.1150.')
        src = BASE/'ЛР5_готово.dt'
        if not src.exists():
            src = select_file('Выбери ЛР5_готово.dt','*.dt')
        candidates = [Path(os.environ[key])/root/'8.5.1.1150'/'bin'/name
                      for key in ('ProgramFiles','ProgramFiles(x86)') if key in os.environ
                      for root in ('1cv8t','1cv8','1cv8tr') for name in ('1cv8t.exe','1cv8.exe')]
        found = list(dict.fromkeys(p for p in candidates if p.exists()))
        exe = found[0] if len(found)==1 else select_file('Учебная 1С 8.5.1.1150 — выбери 1cv8t.exe или 1cv8.exe в bin','*.exe')
        if exe.name.lower() not in ('1cv8t.exe','1cv8.exe'):
            raise ValueError('Нужен исполняемый файл Конфигуратора.')
        print('Платформа:',exe)
        build(exe,src)
    except Exception as e:
        print('Сборка остановлена.',e)
        if sys.stdin.isatty():
            input('Enter для выхода ')
        sys.exit(1)
    if sys.stdin.isatty():
        input('Enter для выхода ')
